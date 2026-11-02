"""Exercise Gazebo text parsing without a running simulator."""

# ============================================================
# Imports
# ============================================================
import pytest

from simulations.flight.gazebo_pose_logger import PoseStreamParser


# ============================================================
# Feed a complete text message through the line-oriented parser
# ============================================================
def parse_records(parser, text):
    """Feed a complete text message through the line-oriented parser."""
    records = []
    for line in text.splitlines():
        record = parser.parse_line(line)
        if record is not None:
            records.append(record)
    return records


# ============================================================
# Test: Read every supported component and preserve defaults for omitted fields
# ============================================================
@pytest.mark.parametrize(
    "position, orientation, expected",
    [
        ("x: 2\ny: -3\nz: 10", "x: 0.1\ny: 0.2\nz: 0.3\nw: 0.9",
         (2.0, -3.0, 10.0, 0.1, 0.2, 0.3, 0.9)),
        ("z: 5", "", (0.0, 0.0, 5.0, 0.0, 0.0, 0.0, 1.0)),
        ("", "w: 0", (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)),
    ],
)
def test_coordinate_fields_and_omitted_defaults(position, orientation, expected):
    """Read every supported component and preserve defaults for omitted fields."""
    parser = PoseStreamParser("drone")
    records = parse_records(parser, f'''header {{
stamp {{
sec: 12
nsec: 34
}}
}}
pose {{
name: "drone"
position {{
{position}
}}
orientation {{
{orientation}
}}
}}
''')

    assert len(records) == 1
    record = records[0]
    assert (record["sim_time_sec"], record["sim_time_nanosec"]) == (12, 34)
    assert tuple(record[key] for key in ("x", "y", "z", "qx", "qy", "qz", "qw")) == expected


# ============================================================
# Test: Ignore other models and wait for all nested target blocks to close
# ============================================================
def test_non_target_pose_and_unknown_nested_block_do_not_end_target_early():
    """Ignore other models and wait for all nested target blocks to close."""
    parser = PoseStreamParser("drone")
    records = parse_records(parser, '''header {
stamp {
sec: 1
nsec: 2
}
}
pose {
name: "other"
}
pose {
name: "drone"
extra {
nested {
}
}
position {
z: 20
}
}
''')
    assert len(records) == 1
    assert records[0]["z"] == 20.0

    # The consumed timestamp must not leak into another pose without a header.
    assert parse_records(parser, 'pose {\nname: "drone"\n}\n') == []
    assert parser.missing_timestamp_count == 1
