import os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "engine"))
import activities as A


@pytest.mark.parametrize("seed", range(20))
def test_generated_mazes_pass(seed):
    m = A.make_good_maze(12, 10, seed)
    path = A.verify_maze(m)
    assert path[0] == m["start"] and path[-1] == m["finish"]


def test_maze_with_loop_holds():
    m = A.make_maze(6, 6, 1)
    # knock down a wall that is still standing inside the grid -> creates a loop
    for (r, c), ws in m["walls"].items():
        if "E" in ws and c + 1 < 6:
            ws.discard("E"); m["walls"][(r, c + 1)].discard("W"); break
    with pytest.raises(A.ActivityError, match="loops"):
        A.verify_maze(m, min_route_share=0)


def test_maze_with_closed_cell_holds():
    m = A.make_maze(6, 6, 2)
    m["walls"][(3, 3)] = set("NSEW")
    for d, (dr, dc) in A.DIRS.items():
        m["walls"][(3 + dr, 3 + dc)].add(A.OPP[d])
    with pytest.raises(A.ActivityError):
        A.verify_maze(m, min_route_share=0)


def test_scramble_passes_and_differs():
    pairs = A.make_scramble(["PILOT", "WINGS", "SKY", "AIRPLANE", "DARING", "LICENSE"], 3)
    A.verify_scramble(pairs)
    assert all(s != a for s, a in pairs)


def test_scramble_giveaway_holds():
    with pytest.raises(A.ActivityError):
        A.verify_scramble([("PILOT", "PILOT")])


def test_match_passes():
    pairs = [("Rosa Parks", "bus boycott"), ("Jesse Owens", "4 Olympic golds"),
             ("Bessie Coleman", "pilot's license"), ("Carver", "peanuts"), ("Henson", "North Pole")]
    right = A.make_match(pairs, 5)
    A.verify_match(pairs, right)


def test_match_straight_across_holds():
    pairs = [("a", "1"), ("b", "2"), ("c", "3")]
    with pytest.raises(A.ActivityError):
        A.verify_match(pairs, ["1", "3", "2"])


def test_short_route_is_held():
    # a 1-row maze has the shortest possible route share only by luck; force a tiny share bar breach
    m = A.make_maze(8, 8, 15)
    with pytest.raises(A.ActivityError, match="too short"):
        A.verify_maze(m, min_route_share=0.99)
