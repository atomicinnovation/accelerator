//! Asks the system's DNS daemon, through Apple's `dns_sd`, for a host's
//! addresses.

use std::ffi::{c_char, c_int, c_void, CStr};
use std::future::poll_fn;
use std::io;
use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr, SocketAddrV4, SocketAddrV6};
use std::os::fd::{AsRawFd, RawFd};
use std::ptr;
use std::task::{Context, Poll};

use tokio::io::unix::AsyncFd;
use tokio::io::Interest;

use super::answers::{Answer, Answers, Family, LookupFailure};

const ANY_INTERFACE: u32 = 0;
const IPV4: u32 = 0x1;
const IPV6: u32 = 0x2;

const MORE_COMING: u32 = 0x1;
const ADDED: u32 = 0x2;
/// Without this flag the daemon says nothing about a name or a family that
/// does not exist.
const RETURN_INTERMEDIATES: u32 = 0x1000;

const NO_ERROR: i32 = 0;
const NO_SUCH_RECORD: i32 = -65554;

#[repr(C)]
struct Service {
    _opaque: [u8; 0],
}

type AddressReply = unsafe extern "C" fn(
    service: *mut Service,
    flags: u32,
    interface: u32,
    error: i32,
    host: *const c_char,
    address: *const libc::sockaddr,
    time_to_live: u32,
    context: *mut c_void,
);

extern "C" {
    fn DNSServiceGetAddrInfo(
        service: *mut *mut Service,
        flags: u32,
        interface: u32,
        protocols: u32,
        host: *const c_char,
        reply: AddressReply,
        context: *mut c_void,
    ) -> i32;
    fn DNSServiceRefSockFD(service: *mut Service) -> c_int;
    fn DNSServiceProcessResult(service: *mut Service) -> i32;
    fn DNSServiceRefDeallocate(service: *mut Service);
}

/// One query for each family, because `dns_sd` leaves everything but the error
/// undefined when it reports an absent record. Only the query it answers says
/// which family is absent.
pub struct Daemon([AsyncFd<Query>; 2]);

impl Daemon {
    /// Must run on a runtime with a reactor.
    pub fn ask(host: &CStr) -> Result<Self, LookupFailure> {
        Ok(Self([
            Self::ask_for(Family::Ipv6, host)?,
            Self::ask_for(Family::Ipv4, host)?,
        ]))
    }

    fn ask_for(
        family: Family,
        host: &CStr,
    ) -> Result<AsyncFd<Query>, LookupFailure> {
        let query = Query::start(family, host)?;
        // SAFETY: the descriptor is the service's own socket. `dns_sd` keeps
        // it open and unchanged until the service is deallocated, even after
        // the daemon has gone. Only dropping the query deallocates it, and
        // `AsyncFd` owns the query and deregisters before dropping it.
        unsafe { AsyncFd::register_with_interest(query, Interest::READABLE) }
            .map_err(|error| LookupFailure::unavailable(&error))
    }

    /// The answers first, then on every later call the fault that followed
    /// them.
    fn take_batch(&mut self) -> Option<Result<Vec<Answer>, LookupFailure>> {
        let mut inboxes =
            self.0.each_mut().map(|query| query.get_mut().inbox());
        let answers: Vec<_> = inboxes
            .iter_mut()
            .flat_map(|inbox| inbox.answers.drain(..))
            .collect();
        if !answers.is_empty() {
            return Some(Ok(answers));
        }
        inboxes
            .iter()
            .find_map(|inbox| inbox.fault.as_ref())
            .map(|fault| Err(fault.to_failure()))
    }

    fn poll_next_batch(
        &mut self,
        context: &mut Context<'_>,
    ) -> Poll<Result<Vec<Answer>, LookupFailure>> {
        loop {
            if let Some(batch) = self.take_batch() {
                return Poll::Ready(batch);
            }
            let mut asleep = true;
            for query in &mut self.0 {
                if let Poll::Ready(ready) = query.poll_read_ready_mut(context) {
                    let mut ready = ready
                        .map_err(|error| LookupFailure::unavailable(&error))?;
                    ready.get_inner_mut().read_answers();
                    ready.clear_ready();
                    asleep = false;
                }
            }
            if asleep {
                return Poll::Pending;
            }
        }
    }
}

impl Answers for Daemon {
    async fn next_batch(&mut self) -> Result<Vec<Answer>, LookupFailure> {
        poll_fn(|context| self.poll_next_batch(context)).await
    }
}

/// The search for one family's addresses. It alone owns both pointers.
struct Query {
    service: *mut Service,
    inbox: *mut Inbox,
}

// SAFETY: neither pointer is tied to a thread. `dns_sd` asks only that no two
// threads use one service at once, and the inbox is plain data on the heap. The
// callback runs only inside `DNSServiceProcessResult`, which needs
// `&mut Query`, so moving the query moves every use of both.
unsafe impl Send for Query {}

impl Query {
    fn start(family: Family, host: &CStr) -> Result<Self, LookupFailure> {
        let protocol = match family {
            Family::Ipv4 => IPV4,
            Family::Ipv6 => IPV6,
        };
        let inbox = Box::into_raw(Box::new(Inbox::of(family)));
        let mut service = ptr::null_mut();
        // SAFETY: `service` is writable and `host` is NUL-terminated, both for
        // the length of the call. `deliver` has the signature the header
        // declares. It is given `inbox`, which outlives the service: `drop`
        // frees it only after deallocating the service. The header describes
        // the context as "the context pointer that was passed to the callout",
        // which this takes to hold beside an error too.
        let code = unsafe {
            DNSServiceGetAddrInfo(
                &raw mut service,
                RETURN_INTERMEDIATES,
                ANY_INTERFACE,
                protocol,
                host.as_ptr(),
                deliver,
                inbox.cast(),
            )
        };
        if code == NO_ERROR {
            return Ok(Self { service, inbox });
        }
        // SAFETY: `inbox` came from `Box::into_raw` above, and a lookup that
        // failed to start leaves no service that could still use it.
        drop(unsafe { Box::from_raw(inbox) });
        Err(Fault::Daemon(code).to_failure())
    }

    const fn inbox(&mut self) -> &mut Inbox {
        // SAFETY: `inbox` came from `Box::into_raw` and is freed only by
        // `drop`. The borrow of the query keeps the callback, the only other
        // user of the inbox, from running while the reference lives.
        unsafe { &mut *self.inbox }
    }

    /// Reads everything the daemon has sent, without waiting for more.
    fn read_answers(&mut self) {
        if let Err(fault) = self.drain() {
            self.inbox().fault.get_or_insert(fault);
        }
    }

    /// Stops at the first error: a service that has failed keeps reporting
    /// its socket as readable, and must not be read again.
    fn drain(&mut self) -> Result<(), Fault> {
        while self.has_something_to_read()? {
            // SAFETY: the service is live until `drop`. The callback this runs
            // takes a reference to the inbox, and `&mut self` shows that no
            // other exists.
            let code = unsafe { DNSServiceProcessResult(self.service) };
            if code != NO_ERROR {
                return Err(Fault::Daemon(code));
            }
        }
        Ok(())
    }

    /// Asked before every read, because the socket is a blocking one and a
    /// wake-up can be false.
    fn has_something_to_read(&self) -> Result<bool, Fault> {
        let mut socket = libc::pollfd {
            fd: self.as_raw_fd(),
            events: libc::POLLIN,
            revents: 0,
        };
        loop {
            // SAFETY: `socket` is one valid `pollfd`, writable for the call.
            let ready = unsafe { libc::poll(&raw mut socket, 1, 0) };
            if ready >= 0 {
                return Ok(ready > 0);
            }
            let error = io::Error::last_os_error();
            if error.kind() != io::ErrorKind::Interrupted {
                return Err(Fault::Socket(error));
            }
        }
    }
}

impl AsRawFd for Query {
    fn as_raw_fd(&self) -> RawFd {
        // SAFETY: the service is live until `drop`, and this only reads the
        // descriptor it holds.
        unsafe { DNSServiceRefSockFD(self.service) }
    }
}

impl Drop for Query {
    fn drop(&mut self) {
        // SAFETY: both pointers are live and owned by this query alone, and
        // `drop` runs once. The service goes first, so that nothing can call
        // back into a freed inbox.
        unsafe {
            DNSServiceRefDeallocate(self.service);
            drop(Box::from_raw(self.inbox));
        }
    }
}

/// What the callback has delivered and the lookup has not yet taken.
struct Inbox {
    family: Family,
    answers: Vec<Answer>,
    fault: Option<Fault>,
}

impl Inbox {
    const fn of(family: Family) -> Self {
        Self {
            family,
            answers: Vec::new(),
            fault: None,
        }
    }

    fn record(&mut self, address: SocketAddr, flags: u32) {
        self.answers.push(if flags & ADDED != 0 {
            Answer::Address(address)
        } else {
            Answer::Withdrawn(address)
        });
        if flags & MORE_COMING != 0 {
            self.answers.push(Answer::MorePromised(self.family));
        }
    }
}

enum Fault {
    Daemon(i32),
    UnreadableAddress,
    Socket(io::Error),
}

impl Fault {
    fn to_failure(&self) -> LookupFailure {
        match self {
            Self::Daemon(code) => {
                LookupFailure::unavailable(&format_args!("dns_sd error {code}"))
            }
            Self::UnreadableAddress => LookupFailure::unavailable(
                &"dns_sd gave an address that could not be read",
            ),
            Self::Socket(error) => LookupFailure::unavailable(error),
        }
    }
}

/// Puts one answer in the inbox. It runs inside C, so it must not panic.
///
/// # Safety
///
/// `context` is a live [`Inbox`] that nothing else refers to during the call.
/// With no error, `address` is as [`socket_address`] requires. Beside any
/// error it may be anything.
unsafe extern "C" fn deliver(
    _service: *mut Service,
    flags: u32,
    _interface: u32,
    error: i32,
    _host: *const c_char,
    address: *const libc::sockaddr,
    _time_to_live: u32,
    context: *mut c_void,
) {
    // SAFETY: the caller guarantees a live inbox with no other reference.
    let inbox = unsafe { &mut *context.cast::<Inbox>() };
    match error {
        NO_ERROR => {
            // SAFETY: there is no error, so the caller guarantees what
            // `socket_address` requires.
            match unsafe { socket_address(address) } {
                Some(address) => inbox.record(address, flags),
                None => {
                    inbox.fault.get_or_insert(Fault::UnreadableAddress);
                }
            }
        }
        NO_SUCH_RECORD => {
            inbox.answers.push(Answer::NoAddress(inbox.family));
        }
        code => {
            inbox.fault.get_or_insert(Fault::Daemon(code));
        }
    }
}

/// A copy of the address, or `None` if it is null or of another family.
///
/// # Safety
///
/// `address` is null, or points at a whole socket address of the kind its
/// family names. It need not be aligned.
unsafe fn socket_address(address: *const libc::sockaddr) -> Option<SocketAddr> {
    if address.is_null() {
        return None;
    }
    // SAFETY: it is not null, so the caller guarantees a readable header, all
    // of whose fields are single bytes.
    let family = unsafe { (*address).sa_family };
    match c_int::from(family) {
        libc::AF_INET => {
            // SAFETY: the family says that a whole `sockaddr_in` is there.
            let ipv4 =
                unsafe { address.cast::<libc::sockaddr_in>().read_unaligned() };
            let ip = Ipv4Addr::from(u32::from_be(ipv4.sin_addr.s_addr));
            Some(SocketAddrV4::new(ip, 0).into())
        }
        libc::AF_INET6 => {
            // SAFETY: the family says that a whole `sockaddr_in6` is there.
            let ipv6 = unsafe {
                address.cast::<libc::sockaddr_in6>().read_unaligned()
            };
            let ip = Ipv6Addr::from(ipv6.sin6_addr.s6_addr);
            Some(SocketAddrV6::new(ip, 0, 0, ipv6.sin6_scope_id).into())
        }
        _ => None,
    }
}

#[cfg(test)]
#[allow(clippy::unwrap_used, clippy::expect_used)]
mod tests {
    use std::ffi::CString;
    use std::future::Future;
    use std::io;
    use std::net::{Ipv4Addr, Ipv6Addr, SocketAddr, SocketAddrV6};
    use std::os::fd::AsRawFd as _;
    use std::ptr;
    use std::sync::mpsc::{channel, Receiver};
    use std::thread;
    use std::time::Duration;

    use tokio::task::unconstrained;
    use tokio::time::timeout;

    use super::{
        deliver, Answer, Answers as _, Daemon, Family, Fault, Inbox,
        LookupFailure, Query, ADDED, MORE_COMING, NO_ERROR, NO_SUCH_RECORD,
    };
    use crate::system_resolver::answers::{gather, Patience};

    const SERVICE_NOT_RUNNING: i32 = -65563;
    const BAD_PARAMETER: i32 = -65540;
    const PROMPTLY: Duration = Duration::from_secs(10);
    const UNDEFINED: *const libc::sockaddr = ptr::without_provenance(1);

    fn unregistered_host() -> CString {
        let name =
            format!("accelerator-{}-unregistered.local", std::process::id());
        CString::new(name).unwrap()
    }

    /// Works on a thread of its own, so that a hang there fails the test here.
    fn in_the_background<T: Send + 'static>(
        work: impl FnOnce() -> T + Send + 'static,
    ) -> Receiver<T> {
        let (done, outcome) = channel();
        thread::spawn(move || done.send(work()));
        outcome
    }

    fn on_a_runtime<T>(work: impl Future<Output = T>) -> T {
        tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .unwrap()
            .block_on(work)
    }

    fn ipv4(last: u8) -> SocketAddr {
        (Ipv4Addr::new(198, 51, 100, last), 0).into()
    }

    fn link_local() -> SocketAddr {
        let ip = Ipv6Addr::new(0xfe80, 0, 0, 0, 0, 0, 0, 1);
        SocketAddrV6::new(ip, 0, 0, 7).into()
    }

    fn daemon_error(code: i32) -> LookupFailure {
        LookupFailure::Unavailable(format!("dns_sd error {code}"))
    }

    impl Inbox {
        fn receive(&mut self, flags: u32, address: SocketAddr) {
            match address {
                SocketAddr::V4(address) => {
                    let address = libc::sockaddr_in {
                        sin_len: 16,
                        sin_family: libc::AF_INET.try_into().unwrap(),
                        sin_port: 0,
                        sin_addr: libc::in_addr {
                            s_addr: u32::from(*address.ip()).to_be(),
                        },
                        sin_zero: [0; 8],
                    };
                    self.receive_raw(
                        flags,
                        NO_ERROR,
                        (&raw const address).cast(),
                    );
                }
                SocketAddr::V6(address) => {
                    let address = libc::sockaddr_in6 {
                        sin6_len: 28,
                        sin6_family: libc::AF_INET6.try_into().unwrap(),
                        sin6_port: 0,
                        sin6_flowinfo: 0,
                        sin6_addr: libc::in6_addr {
                            s6_addr: address.ip().octets(),
                        },
                        sin6_scope_id: address.scope_id(),
                    };
                    self.receive_raw(
                        flags,
                        NO_ERROR,
                        (&raw const address).cast(),
                    );
                }
            }
        }

        fn receive_raw(
            &mut self,
            flags: u32,
            error: i32,
            address: *const libc::sockaddr,
        ) {
            // SAFETY: the context is this inbox, borrowed for the call. Each
            // test that passes no error passes null or a live socket address.
            unsafe {
                deliver(
                    ptr::null_mut(),
                    flags,
                    0,
                    error,
                    ptr::null(),
                    address,
                    0,
                    ptr::from_mut(self).cast(),
                );
            }
        }
    }

    #[test]
    fn a_false_wake_up_does_not_block() {
        let mut query =
            Query::start(Family::Ipv4, &unregistered_host()).unwrap();

        in_the_background(move || query.read_answers())
            .recv_timeout(PROMPTLY)
            .expect("reading ended although nothing had been sent");
    }

    #[test]
    fn a_daemon_that_goes_away_fails_the_lookup_at_once() {
        let far_longer = Duration::from_secs(30);
        let (asked, socket) = channel();
        let lookup = in_the_background(move || {
            on_a_runtime(async {
                let daemon = Daemon::ask(&unregistered_host()).unwrap();
                asked.send(daemon.0[0].get_ref().as_raw_fd()).unwrap();
                gather(
                    daemon,
                    Patience {
                        whole_lookup: far_longer,
                        second_family: far_longer,
                        promised_address: far_longer,
                    },
                )
                .await
            })
        });
        let socket = socket.recv_timeout(far_longer).unwrap();
        thread::sleep(Duration::from_millis(200));

        // SAFETY: it takes no pointer, and the descriptor stays open while the
        // lookup waits.
        let shut = unsafe { libc::shutdown(socket, libc::SHUT_RDWR) };

        assert_eq!(shut, 0);
        assert_eq!(
            lookup.recv_timeout(PROMPTLY).expect("the lookup ended"),
            Err(daemon_error(SERVICE_NOT_RUNNING))
        );
    }

    #[test]
    fn a_lookup_waits_again_once_it_has_read_everything() {
        let quiet = Duration::from_millis(200);
        let heard = in_the_background(move || {
            on_a_runtime(async {
                let mut daemon = Daemon::ask(c"broadcasthost").unwrap();
                let mut heard = daemon.next_batch().await.unwrap();
                // tokio's own budget would otherwise end a busy loop here.
                while let Ok(batch) =
                    unconstrained(timeout(quiet, daemon.next_batch())).await
                {
                    heard.extend(batch.unwrap());
                }
                heard
            })
        });

        let heard = heard
            .recv_timeout(PROMPTLY)
            .expect("the lookup let its thread go");
        assert!(
            heard.contains(&Answer::Address((Ipv4Addr::BROADCAST, 0).into())),
            "{heard:?}"
        );
    }

    #[test]
    fn dropping_a_query_closes_its_socket() {
        let query = Query::start(Family::Ipv4, &unregistered_host()).unwrap();
        let socket = query.as_raw_fd();

        drop(query);

        // SAFETY: it takes no pointer, and `F_GETFD` changes nothing whether or
        // not the descriptor is open.
        let flags = unsafe { libc::fcntl(socket, libc::F_GETFD) };
        assert_eq!(flags, -1);
        assert_eq!(
            io::Error::last_os_error().raw_os_error(),
            Some(libc::EBADF)
        );
    }

    #[test]
    fn a_name_the_daemon_refuses_fails_at_the_start() {
        let host = CString::new("a".repeat(64) + ".example").unwrap();

        assert_eq!(Daemon::ask(&host).err(), Some(daemon_error(BAD_PARAMETER)));
    }

    #[test]
    fn answers_read_before_a_failure_are_delivered_first() {
        for (answered, failed) in [(0, 0), (0, 1), (1, 0)] {
            let batches = in_the_background(move || {
                on_a_runtime(async {
                    let mut daemon = Daemon::ask(&unregistered_host()).unwrap();
                    let inbox = daemon.0[answered].get_mut().inbox();
                    inbox.receive(ADDED, ipv4(1));
                    let inbox = daemon.0[failed].get_mut().inbox();
                    inbox.fault = Some(Fault::Daemon(SERVICE_NOT_RUNNING));
                    [daemon.next_batch().await, daemon.next_batch().await]
                })
            });

            assert_eq!(
                batches.recv_timeout(PROMPTLY).expect("both came at once"),
                [
                    Ok(vec![Answer::Address(ipv4(1))]),
                    Err(daemon_error(SERVICE_NOT_RUNNING)),
                ]
            );
        }
    }

    #[test]
    fn the_callback_translates_each_kind_of_answer() {
        for (flags, address, answers) in [
            (ADDED, ipv4(1), vec![Answer::Address(ipv4(1))]),
            (ADDED, link_local(), vec![Answer::Address(link_local())]),
            (0, ipv4(1), vec![Answer::Withdrawn(ipv4(1))]),
            (
                ADDED | MORE_COMING,
                ipv4(1),
                vec![
                    Answer::Address(ipv4(1)),
                    Answer::MorePromised(Family::Ipv4),
                ],
            ),
            (
                MORE_COMING,
                link_local(),
                vec![
                    Answer::Withdrawn(link_local()),
                    Answer::MorePromised(Family::Ipv6),
                ],
            ),
        ] {
            let mut inbox = Inbox::of(Family::of(address));
            inbox.receive(flags, address);
            assert_eq!(inbox.answers, answers);
        }
    }

    #[test]
    fn an_absent_record_is_of_the_family_asked_for_whatever_comes_with_it() {
        for family in [Family::Ipv4, Family::Ipv6] {
            let mut inbox = Inbox::of(family);
            inbox.receive_raw(ADDED | MORE_COMING, NO_SUCH_RECORD, UNDEFINED);
            assert_eq!(inbox.answers, [Answer::NoAddress(family)]);
        }
    }

    #[test]
    fn the_callback_records_what_went_wrong() {
        let of_no_known_family = libc::sockaddr {
            sa_len: 16,
            sa_family: libc::AF_UNIX.try_into().unwrap(),
            sa_data: [0; 14],
        };
        let unreadable = LookupFailure::Unavailable(
            "dns_sd gave an address that could not be read".to_owned(),
        );
        for (error, address, failure) in [
            (NO_ERROR, ptr::null(), unreadable.clone()),
            (NO_ERROR, &raw const of_no_known_family, unreadable),
            (
                SERVICE_NOT_RUNNING,
                UNDEFINED,
                daemon_error(SERVICE_NOT_RUNNING),
            ),
        ] {
            let mut inbox = Inbox::of(Family::Ipv4);
            inbox.receive_raw(ADDED, error, address);
            assert_eq!(inbox.answers, []);
            assert_eq!(
                inbox.fault.map(|fault| fault.to_failure()),
                Some(failure)
            );
        }
    }
}
