import pytest

from tasks.mac_vm.wall_site import single_packets_of_version_6_in

COUNTS = """\
Name       Mtu   Network       Address            Ipkts Ierrs    Opkts
bridge100  1500  <Link#30>   1:2:3:4:5:6              9     0        9
udp on bridge100
\t0 incoming multicast packet for a closed port
ip6 on bridge100:
\t12 total input datagrams
\t0 datagram forwarded to this interface
\t7 multicast datagrams received
\t8 multicast datagrams sent
icmp6 on bridge100:
\t3 total input messages
"""


def test_only_packets_to_one_receiver_count():
    assert single_packets_of_version_6_in(COUNTS) == 5


def test_a_single_packet_is_written_in_another_way():
    counts = COUNTS.replace("12 total", "1 total").replace("7 multi", "0 multi")
    for many in ("total input datagrams", "multicast datagrams received"):
        counts = counts.replace(many, many.replace("grams", "gram"))

    assert single_packets_of_version_6_in(counts) == 1


@pytest.mark.parametrize("missing", ["total input", "datagrams received"])
def test_a_count_that_is_missing_is_not_zero(missing):
    lines = [line for line in COUNTS.splitlines() if missing not in line]

    assert single_packets_of_version_6_in("\n".join(lines)) is None


def test_no_answer_is_no_count():
    assert single_packets_of_version_6_in("") is None
