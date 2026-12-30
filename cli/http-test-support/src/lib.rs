//! A minimal std-only HTTP/1.1 mock server for the workspace's client tests:
//! per-`(method, path)` responses, hit counts, and the request bodies,
//! query strings and headers a test needs to assert an outbound request was
//! built as intended.
//!
//! Deliberately hand-rolled rather than built on `wiremock`, `mockito` or
//! `httpmock`: none of them can hold a connection open after promising a body
//! ([`Route::Stall`]), which is what makes a client's read timeout observable,
//! so the hand-rolled responder would survive alongside any of them.
//!
//! The server panics on a setup mistake — a poisoned lock, an unbindable
//! loopback port — because that is a fault in the test harness rather than a
//! condition a caller can recover from.
#![allow(clippy::expect_used, clippy::missing_panics_doc)]

#[cfg(target_os = "macos")]
pub mod system_dns;

use std::collections::HashMap;
use std::io::{BufRead as _, BufReader, Read as _, Write as _};
use std::net::{SocketAddr, TcpListener, TcpStream};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

/// The status returned for a request matching no registered route, chosen
/// outside the range any route registers so a mis-keyed registration fails
/// loudly rather than being mistaken for a deliberate 404.
pub const UNMATCHED_STATUS: u16 = 599;

/// What the server returns for a `(method, path)` pair.
#[derive(Clone)]
pub enum Route {
    /// This status with this JSON body and a JSON content type.
    Json { status: u16, body: String },
    /// This status with these bytes and no content type.
    Bytes { status: u16, body: Vec<u8> },
    /// This status with an empty body.
    Status(u16),
    /// This status with these response headers and this body — the shape a
    /// client's `Retry-After` handling needs.
    Headers {
        status: u16,
        headers: Vec<(String, String)>,
        body: String,
    },
    /// A redirect response to this absolute Location.
    Redirect { status: u16, location: String },
    /// These bytes as the whole response, unvalidated — the shape a header
    /// that is not UTF-8 needs.
    Raw(Vec<u8>),
    /// 500 for the first `fail_times` hits, then 200 with the bytes.
    FlakyThenOk { fail_times: usize, body: Vec<u8> },
    /// One response per hit, in order, with the last repeating once the
    /// sequence is exhausted.
    ///
    /// The shape a single-endpoint API needs: Linear posts every operation to
    /// `/graphql`, so a `(method, path)` key cannot distinguish a create from
    /// the `show` that follows it.
    Sequence(Vec<Route>),
    /// Send headers promising a body, then go idle for this long without
    /// sending it — so the client's body read stalls (exercises read timeout).
    Stall(Duration),
    /// Promise the whole body in the headers, then send only its first `sent`
    /// bytes and close — so the client's streamed read ends short of the
    /// promised length (exercises a broken-transfer retry). A `sent` past the
    /// body's length sends the whole body.
    Truncated { body: Vec<u8>, sent: usize },
    /// Promise the whole body in the headers, then send it one byte at a
    /// time with this gap before each — so every read the client makes
    /// completes, while the whole body arrives only slowly (exercises a
    /// deadline over the whole transfer rather than each read).
    Trickle { body: Vec<u8>, gap: Duration },
    /// Wait this long, then answer with `route` — a slow but successful
    /// response, for a deadline that spans several requests.
    Delayed { delay: Duration, route: Box<Route> },
    /// Whatever this function answers for the request body — the seam a
    /// protocol layered over HTTP routes through when the path alone cannot
    /// tell its requests apart. The answer is sent as given, so it must
    /// already be one response rather than a per-hit route.
    ByBody(Responder),
    /// Close the listener, then answer this status with an empty body — so a
    /// client that retries the response is refused at connect, after a
    /// request that reached the server.
    StatusThenShutdown(u16),
}

/// Answers a request from its body; see [`Route::ByBody`].
pub type Responder = Arc<dyn Fn(&[u8]) -> Route + Send + Sync>;

impl Route {
    /// The response this route gives on its `index`th hit, counting from
    /// zero. The last entry of a sequence repeats rather than falling through
    /// to the unmatched status, which would turn one missing entry into a
    /// confusing 599.
    #[must_use]
    pub fn for_hit(self, index: usize) -> Self {
        match self {
            Self::Sequence(responses) => {
                let last = responses.len().saturating_sub(1);
                responses
                    .get(index.min(last))
                    .cloned()
                    .unwrap_or(Self::Status(UNMATCHED_STATUS))
            }
            Self::FlakyThenOk { fail_times, body } => {
                if index < fail_times {
                    Self::Status(500)
                } else {
                    Self::Bytes { status: 200, body }
                }
            }
            Self::Delayed { delay, route } => Self::Delayed {
                delay,
                route: Box::new(route.for_hit(index)),
            },
            other => other,
        }
    }
}

/// The routing and recording key: a method and a path, with any query string
/// held separately so a test can assert on it.
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub struct RequestKey {
    pub method: String,
    pub path: String,
}

impl RequestKey {
    #[must_use]
    pub fn new(method: &str, path: &str) -> Self {
        Self {
            method: method.to_ascii_uppercase(),
            path: path.to_owned(),
        }
    }

    #[must_use]
    pub fn get(path: &str) -> Self {
        Self::new("GET", path)
    }

    #[must_use]
    pub fn post(path: &str) -> Self {
        Self::new("POST", path)
    }

    #[must_use]
    pub fn put(path: &str) -> Self {
        Self::new("PUT", path)
    }
}

#[derive(Clone)]
struct Received {
    arrived: Instant,
    query: Option<String>,
    headers: HashMap<String, String>,
    body: Vec<u8>,
}

#[derive(Default)]
struct Record {
    hits: usize,
    all: Vec<Received>,
}

struct Shared {
    routes: Mutex<HashMap<RequestKey, Route>>,
    records: Mutex<HashMap<RequestKey, Record>>,
    stop: AtomicBool,
    closed: AtomicBool,
}

pub struct MockHTTPServer {
    address: SocketAddr,
    shared: Arc<Shared>,
}

impl MockHTTPServer {
    /// Binds an ephemeral loopback port and starts serving in a background
    /// thread.
    #[must_use]
    pub fn start() -> Self {
        Self::start_on("127.0.0.1:0")
    }

    /// Binds `address`, such as `[::1]:0` for an IPv6 loopback port, and
    /// starts serving in a background thread.
    #[must_use]
    pub fn start_on(address: &str) -> Self {
        let listener = TcpListener::bind(address).expect("bind mock");
        let address = listener.local_addr().expect("addr");
        listener.set_nonblocking(true).expect("nonblocking");
        let shared = Arc::new(Shared {
            routes: Mutex::new(HashMap::new()),
            records: Mutex::new(HashMap::new()),
            stop: AtomicBool::new(false),
            closed: AtomicBool::new(false),
        });
        let server_shared = Arc::clone(&shared);
        thread::spawn(move || {
            serve(&listener, &server_shared);
            drop(listener);
            server_shared.closed.store(true, Ordering::SeqCst);
        });
        Self { address, shared }
    }

    /// The base URL for the server (no trailing slash).
    #[must_use]
    pub fn base_url(&self) -> String {
        format!("http://{}", self.address)
    }

    #[must_use]
    pub const fn address(&self) -> SocketAddr {
        self.address
    }

    pub fn route(&self, key: RequestKey, route: Route) {
        self.shared
            .routes
            .lock()
            .expect("routes")
            .insert(key, route);
    }

    /// How many requests exactly matching `key` were received.
    #[must_use]
    pub fn hits(&self, key: &RequestKey) -> usize {
        self.shared
            .records
            .lock()
            .expect("records")
            .get(key)
            .map_or(0, |record| record.hits)
    }

    /// When each request matching `key` arrived, in arrival order — the
    /// spacing a paced client's tests assert on.
    #[must_use]
    pub fn hit_instants(&self, key: &RequestKey) -> Vec<Instant> {
        self.shared
            .records
            .lock()
            .expect("records")
            .get(key)
            .map(|record| {
                record.all.iter().map(|received| received.arrived).collect()
            })
            .unwrap_or_default()
    }

    /// The body of the most recent request matching `key`, or `None` if no
    /// such request was received.
    #[must_use]
    pub fn last_body(&self, key: &RequestKey) -> Option<Vec<u8>> {
        self.with_last(key, |received| Some(received.body.clone()))
    }

    /// Every request body matching `key`, in the order the requests arrived —
    /// the per-hit log a single-endpoint API needs, where two POSTs to one
    /// `(method, path)` key would otherwise overwrite each other in `last_*`.
    #[must_use]
    pub fn bodies(&self, key: &RequestKey) -> Vec<Vec<u8>> {
        self.shared
            .records
            .lock()
            .expect("records")
            .get(key)
            .map(|record| {
                record
                    .all
                    .iter()
                    .map(|received| received.body.clone())
                    .collect()
            })
            .unwrap_or_default()
    }

    /// Every query string matching `key`, without its leading `?`, in the
    /// order the requests arrived — the per-hit log a test needs when several
    /// requests to one key carry different queries.
    #[must_use]
    pub fn queries(&self, key: &RequestKey) -> Vec<Option<String>> {
        self.shared
            .records
            .lock()
            .expect("records")
            .get(key)
            .map(|record| {
                record
                    .all
                    .iter()
                    .map(|received| received.query.clone())
                    .collect()
            })
            .unwrap_or_default()
    }

    /// The query string of the most recent request matching `key`, without
    /// its leading `?`, or `None` if there was no such request or it carried
    /// no query.
    #[must_use]
    pub fn last_query(&self, key: &RequestKey) -> Option<String> {
        self.with_last(key, |received| received.query.clone())
    }

    /// The named header of the most recent request matching `key`, matched
    /// case-insensitively.
    #[must_use]
    pub fn last_header(&self, key: &RequestKey, name: &str) -> Option<String> {
        let name = name.to_ascii_lowercase();
        self.with_last(key, |received| received.headers.get(&name).cloned())
    }

    fn with_last<T>(
        &self,
        key: &RequestKey,
        read: impl FnOnce(&Received) -> Option<T>,
    ) -> Option<T> {
        self.shared
            .records
            .lock()
            .expect("records")
            .get(key)
            .and_then(|record| record.all.last())
            .and_then(read)
    }
}

impl Drop for MockHTTPServer {
    fn drop(&mut self) {
        self.shared.stop.store(true, Ordering::SeqCst);
    }
}

fn serve(listener: &TcpListener, shared: &Arc<Shared>) {
    while !shared.stop.load(Ordering::SeqCst) {
        match listener.accept() {
            Ok((stream, _)) => {
                let conn_shared = Arc::clone(shared);
                thread::spawn(move || {
                    let _ = handle(stream, &conn_shared);
                });
            }
            Err(ref error)
                if error.kind() == std::io::ErrorKind::WouldBlock =>
            {
                thread::sleep(Duration::from_millis(5));
            }
            Err(_) => break,
        }
    }
}

/// The request line, its headers and its body, read before any response byte
/// is written.
struct Incoming {
    key: RequestKey,
    query: Option<String>,
    headers: HashMap<String, String>,
    body: Vec<u8>,
}

fn read_request(
    reader: &mut BufReader<TcpStream>,
) -> std::io::Result<Incoming> {
    let mut request_line = String::new();
    reader.read_line(&mut request_line)?;

    let mut parts = request_line.split_whitespace();
    let method = parts.next().unwrap_or("GET").to_ascii_uppercase();
    let target = parts.next().unwrap_or("/");
    let (path, query) = target.split_once('?').map_or_else(
        || (target.to_owned(), None),
        |(path, query)| (path.to_owned(), Some(query.to_owned())),
    );

    let mut headers: HashMap<String, String> = HashMap::new();
    let mut header = String::new();
    loop {
        header.clear();
        let read = reader.read_line(&mut header)?;
        if read == 0 || header == "\r\n" || header == "\n" {
            break;
        }
        if let Some((name, value)) = header.split_once(':') {
            headers.insert(
                name.trim().to_ascii_lowercase(),
                value.trim().to_owned(),
            );
        }
    }

    let content_length = headers
        .get("content-length")
        .and_then(|value| value.parse::<usize>().ok())
        .unwrap_or(0);
    let mut body = vec![0_u8; content_length];
    if content_length > 0 {
        reader.read_exact(&mut body)?;
    }

    Ok(Incoming {
        key: RequestKey { method, path },
        query,
        headers,
        body,
    })
}

fn handle(mut stream: TcpStream, shared: &Arc<Shared>) -> std::io::Result<()> {
    // The accepted socket may inherit the listener's non-blocking flag; force
    // blocking so a large body's write_all cannot fail with WouldBlock.
    stream.set_nonblocking(false)?;
    let mut reader = BufReader::new(stream.try_clone()?);
    let Incoming {
        key,
        query,
        headers,
        body,
    } = read_request(&mut reader)?;
    // Record before any response byte is written: the retry-count assertions
    // read this the instant the client call returns.
    let index = record(
        shared,
        &key,
        Received {
            arrived: Instant::now(),
            query,
            headers,
            body: body.clone(),
        },
    );
    let routed = shared.routes.lock().expect("routes").get(&key).cloned();
    let route = routed
        .map(|route| match route.for_hit(index) {
            Route::ByBody(answer) => answer(&body),
            response => response,
        })
        .map(after_any_delay);
    let response = match route {
        Some(Route::Json { status, body }) => http_response(
            status,
            &[("Content-Type", "application/json")],
            body.as_bytes(),
        ),
        Some(Route::Bytes { status, body }) => {
            http_response(status, &[], &body)
        }
        Some(Route::Status(status)) => http_response(status, &[], &[]),
        Some(Route::StatusThenShutdown(status)) => {
            close_listener(shared);
            http_response(status, &[], &[])
        }
        Some(Route::Headers {
            status,
            headers,
            body,
        }) => {
            let borrowed: Vec<(&str, &str)> = headers
                .iter()
                .map(|(name, value)| (name.as_str(), value.as_str()))
                .collect();
            http_response(status, &borrowed, body.as_bytes())
        }
        Some(Route::Redirect { status, location }) => {
            http_response(status, &[("Location", location.as_str())], &[])
        }
        Some(
            Route::FlakyThenOk { .. } | Route::Sequence(_) | Route::ByBody(_),
        ) => {
            unreachable!("a route resolves to one response before dispatch")
        }
        Some(Route::Delayed { .. }) => {
            unreachable!("after_any_delay unwraps delays before dispatch")
        }
        Some(Route::Stall(delay)) => {
            // Promise a body in the headers, flush them, then stall without
            // sending it, so the client blocks reading the body.
            stream.write_all(
                b"HTTP/1.1 200 OK\r\nContent-Length: 16\r\nConnection: close\r\n\r\n",
            )?;
            stream.flush()?;
            thread::sleep(delay);
            return Ok(());
        }
        Some(Route::Raw(response)) => {
            stream.write_all(&response)?;
            stream.flush()?;
            return Ok(());
        }
        Some(Route::Truncated { body, sent }) => {
            let headers = format!(
                "HTTP/1.1 200 OK\r\nContent-Length: {}\r\n\
                 Connection: close\r\n\r\n",
                body.len()
            );
            stream.write_all(headers.as_bytes())?;
            stream.write_all(&body[..sent.min(body.len())])?;
            stream.flush()?;
            return Ok(());
        }
        Some(Route::Trickle { body, gap }) => {
            return trickle(&mut stream, &body, gap);
        }
        None => http_response(UNMATCHED_STATUS, &[], &[]),
    };
    stream.write_all(&response)?;
    stream.flush()?;
    // Read-to-end guard so the client isn't reset before it reads the body.
    let mut sink = Vec::new();
    let _ = reader.get_mut().read_to_end(&mut sink);
    Ok(())
}

fn trickle(
    stream: &mut TcpStream,
    body: &[u8],
    gap: Duration,
) -> std::io::Result<()> {
    let headers = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n\
         Content-Length: {}\r\nConnection: close\r\n\r\n",
        body.len()
    );
    stream.write_all(headers.as_bytes())?;
    stream.flush()?;
    for byte in body {
        thread::sleep(gap);
        stream.write_all(&[*byte])?;
        stream.flush()?;
    }
    Ok(())
}

fn close_listener(shared: &Shared) {
    shared.stop.store(true, Ordering::SeqCst);
    while !shared.closed.load(Ordering::SeqCst) {
        thread::sleep(Duration::from_millis(1));
    }
}

/// A loopback base URL on a port nothing listens on, so a request to it is
/// refused at connect. A drawn port another process has since bound is
/// redrawn, up to three times.
#[must_use]
pub fn refused_base_url() -> String {
    (0..3)
        .find_map(|_| {
            let port = TcpListener::bind("127.0.0.1:0")
                .and_then(|listener| listener.local_addr())
                .expect("bind a probe port")
                .port();
            TcpStream::connect(("127.0.0.1", port))
                .is_err()
                .then(|| format!("http://127.0.0.1:{port}"))
        })
        .expect("every drawn loopback port was rebound before it was probed")
}

/// Records the request and returns how many requests to its key preceded it.
fn record(shared: &Shared, key: &RequestKey, received: Received) -> usize {
    let mut records = shared.records.lock().expect("records");
    let record = records.entry(key.clone()).or_default();
    record.all.push(received);
    record.hits += 1;
    let preceding = record.hits - 1;
    drop(records);
    preceding
}

fn after_any_delay(route: Route) -> Route {
    match route {
        Route::Delayed { delay, route } => {
            thread::sleep(delay);
            after_any_delay(*route)
        }
        other => other,
    }
}

fn http_response(code: u16, headers: &[(&str, &str)], body: &[u8]) -> Vec<u8> {
    let mut bytes = format!(
        "HTTP/1.1 {code} status\r\n\
         Content-Length: {length}\r\n\
         Connection: close\r\n",
        length = body.len()
    )
    .into_bytes();
    for (name, value) in headers {
        bytes.extend_from_slice(format!("{name}: {value}\r\n").as_bytes());
    }
    bytes.extend_from_slice(b"\r\n");
    bytes.extend_from_slice(body);
    bytes
}
