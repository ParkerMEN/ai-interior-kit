#!/usr/bin/env python3
"""Reproducible, static audit of the GOSTINKA E-01 planning reservations.

This checks arithmetic and recorded axis-aligned planning envelopes. It is not
an ergonomic, safety, door-kinematics, construction, or owner-approval check.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import yaml


class UniqueKeyLoader(yaml.SafeLoader):
    """Reject duplicate mapping keys instead of silently keeping the last one."""


def _construct_unique_mapping(loader: UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False) -> dict:
    loader.flatten_mapping(node)
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in result
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found an unhashable mapping key",
                key_node.start_mark,
            ) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
    _construct_unique_mapping,
)


Rect = dict[str, tuple[float, float]]


def rect(value: dict[str, Any], label: str) -> Rect:
    try:
        x = tuple(float(v) for v in value["x"])
        y = tuple(float(v) for v in value["y"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"{label}: expected x:[min,max] and y:[min,max]") from exc
    if len(x) != 2 or len(y) != 2 or x[0] > x[1] or y[0] > y[1]:
        raise ValueError(f"{label}: invalid rectangle bounds {value!r}")
    return {"x": x, "y": y}


def intersection_mm2(a: Rect, b: Rect) -> float:
    dx = max(0.0, min(a["x"][1], b["x"][1]) - max(a["x"][0], b["x"][0]))
    dy = max(0.0, min(a["y"][1], b["y"][1]) - max(a["y"][0], b["y"][0]))
    return dx * dy


def axis_gap_mm(a: Rect, b: Rect, axis: str) -> float:
    if a[axis][1] <= b[axis][0]:
        return b[axis][0] - a[axis][1]
    if b[axis][1] <= a[axis][0]:
        return a[axis][0] - b[axis][1]
    return 0.0


def area_m2(value: Rect) -> float:
    return (value["x"][1] - value["x"][0]) * (value["y"][1] - value["y"][0]) / 1_000_000


def rounded(value: float) -> float:
    return round(float(value), 6)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    raw = args.config.read_bytes()
    model = yaml.load(raw.decode("utf-8"), Loader=UniqueKeyLoader)
    if not isinstance(model, dict):
        raise ValueError("apartment.yaml did not parse into a mapping")

    checks: list[dict[str, Any]] = []

    def record(name: str, actual: Any, expected: Any, passed: bool, note: str = "") -> None:
        checks.append({
            "name": name,
            "passed": bool(passed),
            "actual": actual,
            "expected": expected,
            "note": note,
        })

    def equal(name: str, actual: Any, expected: Any, note: str = "") -> None:
        record(name, actual, expected, actual == expected, note)

    def close(name: str, actual: float, expected: float, note: str = "", tolerance: float = 1e-6) -> None:
        record(name, rounded(actual), expected, math.isclose(float(actual), float(expected), abs_tol=tolerance), note)

    def no_overlap(name: str, a: Rect, b: Rect, note: str = "") -> None:
        overlap = intersection_mm2(a, b) / 1_000_000
        close(name, overlap, 0.0, note)

    planning = model["planning_reservations"]
    c3 = planning["coordinated_layout_candidate_03"]
    comparison = c3["full_K2_vs_rotated_desk_comparison"]
    candidate = comparison["owner_control_sofa_full_K2_desk_search"]
    common = candidate["common_geometry"]
    door_boxes_data = model["projection"]["layout_comparison"]["door_swing_reference_bounds_owner_mm"]
    door_room = rect(door_boxes_data["D-ROOM"], "D-ROOM swing box")
    door_balcony = rect(door_boxes_data["D-BALCONY"], "D-BALCONY swing box")

    kitchen = rect(common["kitchen_bounds_owner_mm"], "K2 kitchen")
    aisle = rect(common["kitchen_working_aisle_bounds_owner_mm"], "K2 working aisle")
    sofa = rect(common["sofa_open_bounds_owner_mm"], "owner-control open sofa")
    folded_sofa = rect(common["sofa_folded_body_bounds_owner_mm"], "owner-control folded sofa body")
    mattress = rect(common["guest_mattress_bounds_owner_mm"], "guest mattress")

    sofa_width = sofa["x"][1] - sofa["x"][0]
    sofa_depth = sofa["y"][1] - sofa["y"][0]
    mattress_width = mattress["x"][1] - mattress["x"][0]
    mattress_depth = mattress["y"][1] - mattress["y"][0]
    kitchen_run = sum(float(v) for v in common["kitchen_modules_mm"])
    aisle_width = aisle["x"][1] - aisle["x"][0]

    equal(
        "owner_control_sofa_orientation",
        "2000 MM ALONG Y" in common["sofa_orientation"],
        True,
        "Checks the orientation fixed by DEC-G20-SOFA-ENVELOPE-001.",
    )
    close("owner_control_open_sofa_width_mm", sofa_width, 1400)
    close("owner_control_open_sofa_length_mm", sofa_depth, 2000)
    close("guest_mattress_width_mm", mattress_width, 1600)
    close("guest_mattress_length_mm", mattress_depth, 2000)
    close("K2_module_run_total_mm", kitchen_run, 2400)
    close("K2_working_aisle_width_mm", aisle_width, 1067)

    # Recompute the fixed-envelope conflicts; zero area means no 2D rectangle overlap.
    fixed_pairs = [
        ("guest_mattress_vs_open_sofa", mattress, sofa),
        ("guest_mattress_vs_K2_cabinets", mattress, kitchen),
        ("guest_mattress_vs_D_ROOM_swing_box", mattress, door_room),
        ("guest_mattress_vs_D_BALCONY_swing_box", mattress, door_balcony),
        ("open_sofa_vs_K2_cabinets", sofa, kitchen),
        ("open_sofa_vs_D_ROOM_swing_box", sofa, door_room),
        ("open_sofa_vs_D_BALCONY_swing_box", sofa, door_balcony),
        ("folded_sofa_vs_K2_cabinets", folded_sofa, kitchen),
        ("folded_sofa_vs_D_ROOM_swing_box", folded_sofa, door_room),
        ("folded_sofa_vs_D_BALCONY_swing_box", folded_sofa, door_balcony),
    ]
    for name, a, b in fixed_pairs:
        no_overlap(name, a, b, "Static, axis-aligned plan rectangles only.")

    fixed_gaps = {
        "sofa_to_D_ROOM_swing_box_y_mm": axis_gap_mm(sofa, door_room, "y"),
        "sofa_to_guest_mattress_x_mm": axis_gap_mm(sofa, mattress, "x"),
        "mattress_to_D_ROOM_swing_box_x_mm": axis_gap_mm(mattress, door_room, "x"),
        "mattress_to_K2_cabinet_front_x_mm": axis_gap_mm(mattress, kitchen, "x"),
        "mattress_to_D_BALCONY_swing_box_y_mm": axis_gap_mm(mattress, door_balcony, "y"),
    }
    for key, expected in {
        "sofa_to_D_ROOM_swing_box_y_mm": 100,
        "sofa_to_guest_mattress_x_mm": 50,
        "mattress_to_D_ROOM_swing_box_x_mm": 200,
        "mattress_to_K2_cabinet_front_x_mm": 290,
        "mattress_to_D_BALCONY_swing_box_y_mm": 430,
    }.items():
        close(key, fixed_gaps[key], expected)

    # Derive the studio's owner-coordinate boundary from the canonical CAD transform.
    basis = model["meta"]["basis"]
    transform_match = re.search(r"Y_CAD\s*=\s*(\d+)\s*-\s*Y_owner", basis)
    if not transform_match:
        raise ValueError("Could not read Y_CAD = constant - Y_owner from meta.basis")
    y_offset = float(transform_match.group(1))
    studio = next(room for room in model["rooms"] if room["id"] == "STUDIO")
    studio_points = studio["polygon"]
    studio_x = [float(point[0]) for point in studio_points]
    studio_y_cad = [float(point[1]) for point in studio_points]
    studio_bounds = {
        "x": (min(studio_x), max(studio_x)),
        "y": (y_offset - max(studio_y_cad), y_offset - min(studio_y_cad)),
    }
    south_boundary_y = studio_bounds["y"][1]

    desk_search = candidate["desk_search_counts"]
    route = candidate["route_700mm"]
    route_bands_data = route["corridor_bands_owner_mm"]
    route_horizontal = rect(route_bands_data["horizontal_leg"], "700-mm horizontal route band")
    route_vertical = rect(route_bands_data["vertical_leg"], "700-mm vertical route band")
    route_modes = route["mode_conditions"]

    equal(
        "bounded_25mm_search_unrotated_1200x800_recorded_count",
        desk_search["unrotated_1200x800"]["valid_table_positions_found"],
        0,
        "Recorded search result from apartment.yaml; the search itself is not replayed by this audit.",
    )
    equal(
        "bounded_25mm_search_rotated_800x1200_recorded_count",
        desk_search["rotated_800x1200"]["valid_table_and_north_operator_positions_found"],
        26,
        "Recorded search result from apartment.yaml; the selected position is independently rechecked below.",
    )
    equal(
        "bounded_25mm_search_compact_800x800_recorded_count",
        desk_search["compact_800x800"]["valid_table_and_north_operator_positions_found"],
        234,
        "Recorded search result from apartment.yaml; the selected position is independently rechecked below.",
    )

    desk_metrics: dict[str, Any] = {}
    for option_name in ("rotated_800x1200", "compact_800x800"):
        option = desk_search[option_name]
        table = rect(option["selected_test_bounds_owner_mm"], f"{option_name} tabletop")
        operator = rect(option["operator_zone_bounds_owner_mm"], f"{option_name} operator zone")

        no_overlap(f"{option_name}_table_vs_open_sofa", table, sofa)
        no_overlap(f"{option_name}_table_vs_guest_mattress", table, mattress)
        no_overlap(f"{option_name}_table_vs_K2_cabinets", table, kitchen)
        no_overlap(f"{option_name}_table_vs_D_ROOM_swing_box", table, door_room)
        no_overlap(f"{option_name}_table_vs_D_BALCONY_swing_box", table, door_balcony)
        no_overlap(f"{option_name}_table_vs_route_horizontal_leg", table, route_horizontal)
        no_overlap(f"{option_name}_table_vs_route_vertical_leg", table, route_vertical)
        no_overlap(f"{option_name}_operator_vs_route_horizontal_leg", operator, route_horizontal)
        no_overlap(f"{option_name}_operator_vs_route_vertical_leg", operator, route_vertical)

        option_gaps = {
            "table_to_sofa_x_mm": axis_gap_mm(table, sofa, "x"),
            "table_to_mat_y_mm": axis_gap_mm(table, mattress, "y"),
            "table_to_south_boundary_y_mm": south_boundary_y - table["y"][1],
            "table_to_K2_aisle_x_mm": axis_gap_mm(table, aisle, "x"),
            "table_to_D_BALCONY_swing_box_x_mm": axis_gap_mm(table, door_balcony, "x"),
            "operator_to_route_x_mm": axis_gap_mm(operator, route_vertical, "x"),
            "operator_mat_overlap_m2": intersection_mm2(operator, mattress) / 1_000_000,
        }
        desk_metrics[option_name] = {
            "table_bounds_owner_mm": option["selected_test_bounds_owner_mm"],
            "operator_bounds_owner_mm": option["operator_zone_bounds_owner_mm"],
            "table_area_m2": rounded(area_m2(table)),
            "gaps_mm": {k: rounded(v) for k, v in option_gaps.items() if not k.endswith("_m2")},
            "operator_mat_overlap_m2": rounded(option_gaps["operator_mat_overlap_m2"]),
        }

    expected_desk_metrics = {
        "rotated_800x1200": {
            "table_to_sofa_x_mm": 50,
            "table_to_mat_y_mm": 0,
            "table_to_south_boundary_y_mm": 30,
            "table_to_K2_aisle_x_mm": 23,
            "table_to_D_BALCONY_swing_box_x_mm": 250,
            "operator_to_route_x_mm": 275,
            "operator_mat_overlap_m2": 0.66,
            "table_area_m2": 0.96,
        },
        "compact_800x800": {
            "table_to_sofa_x_mm": 50,
            "table_to_mat_y_mm": 200,
            "table_to_south_boundary_y_mm": 230,
            "table_to_K2_aisle_x_mm": 23,
            "table_to_D_BALCONY_swing_box_x_mm": 250,
            "operator_to_route_x_mm": 275,
            "operator_mat_overlap_m2": 0.495,
            "table_area_m2": 0.64,
        },
    }
    for option_name, expected_values in expected_desk_metrics.items():
        actual_values = desk_metrics[option_name]
        for metric, expected in expected_values.items():
            if metric == "table_area_m2":
                actual = actual_values["table_area_m2"]
            elif metric == "operator_mat_overlap_m2":
                actual = actual_values["operator_mat_overlap_m2"]
            else:
                actual = actual_values["gaps_mm"][metric]
            close(f"{option_name}_{metric}", actual, expected)

    area_original = 1200 * 800 / 1_000_000
    area_compact = 800 * 800 / 1_000_000
    area_loss_percent = (area_original - area_compact) / area_original * 100
    close("compact_800x800_worktop_area_loss_percent", area_loss_percent, 33.333333, tolerance=0.00001)

    # Route geometry: the guest mattress is intentionally crossed; cooking and transit alternate.
    close("route_horizontal_leg_width_mm", route_horizontal["y"][1] - route_horizontal["y"][0], 700)
    close("route_vertical_leg_width_mm", route_vertical["x"][1] - route_vertical["x"][0], 700)
    expected_modes = {"day_idle", "active_work", "owner_sleep", "guest_night"}
    equal("route_has_four_named_modes", sorted(route_modes), sorted(expected_modes))
    route_mat_overlap = (
        intersection_mm2(route_horizontal, mattress)
        + intersection_mm2(route_vertical, mattress)
    ) / 1_000_000
    close("route_guest_mattress_overlap_m2", route_mat_overlap, 1.70)
    close(
        "guest_mattress_overlap_with_shared_K2_aisle_m2",
        intersection_mm2(mattress, aisle) / 1_000_000,
        1.554,
    )
    route_entry_cross_section = {
        "x": (route_horizontal["x"][0], route_horizontal["x"][0] + 700),
        "y": route_horizontal["y"],
    }
    route_balcony_cross_section = {
        "x": route_vertical["x"],
        "y": route_vertical["y"],
    }
    close("D_ROOM_opening_side_margin_mm", route_entry_cross_section["x"][0] - door_room["x"][0], 100)
    close("D_ROOM_opening_other_side_margin_mm", door_room["x"][1] - route_entry_cross_section["x"][1], 100)
    close("D_BALCONY_opening_side_margin_mm", route_balcony_cross_section["x"][0] - door_balcony["x"][0], 50)
    close("D_BALCONY_opening_other_side_margin_mm", door_balcony["x"][1] - route_balcony_cross_section["x"][1], 50)
    close("route_to_K2_cabinet_front_mm", kitchen["x"][0] - route_vertical["x"][1], 90)
    compact_table = rect(desk_search["compact_800x800"]["selected_test_bounds_owner_mm"], "compact 800x800 tabletop")
    rotated_table = rect(desk_search["rotated_800x1200"]["selected_test_bounds_owner_mm"], "rotated 800x1200 tabletop")
    close("route_to_800x800_table_mm", axis_gap_mm(route_vertical, compact_table, "x"), 300)
    close("route_to_800x1200_table_mm", axis_gap_mm(route_vertical, rotated_table, "x"), 300)
    close("route_to_compact_operator_zone_mm", route_vertical["x"][0] - desk_search["compact_800x800"]["operator_zone_bounds_owner_mm"]["x"][1], 275)
    close("route_south_threshold_reserve_mm", south_boundary_y - route_vertical["y"][1], 5)

    # The 100-mm-north-shift alternative: full runs collide, only the partial 1250x555 core clears.
    shifted = c3["sofa_north_shift_test_100"]
    shifted_sofa = rect(shifted["opened_sleeping_surface_bounds_owner_mm"], "100-mm shifted open sofa")
    shifted_folded = rect(shifted["folded_body_bounds_owner_mm"], "100-mm shifted folded sofa")
    intersection_tests = shifted["kitchen_intersection_test"]
    for run_name in ("run_2000_base_depth_455", "run_2400_base_depth_455"):
        run = rect(intersection_tests[run_name]["bounds_owner_mm"], run_name)
        open_overlap = intersection_mm2(shifted_sofa, run) / 1_000_000
        folded_overlap = intersection_mm2(shifted_folded, run) / 1_000_000
        close(f"{run_name}_open_sofa_overlap_m2", open_overlap, 0.175)
        close(f"{run_name}_folded_sofa_overlap_m2", folded_overlap, 0.125)

    partial_core = c3["kitchen_core_depth_555_test"]
    core = rect(partial_core["bounds_owner_mm"], "1250x555 partial kitchen core")
    no_overlap("1250x555_partial_core_vs_shifted_open_sofa", core, shifted_sofa)
    close("1250x555_partial_core_to_shifted_sofa_gap_mm", axis_gap_mm(core, shifted_sofa, "x"), 20)
    close("1250x555_partial_core_width_mm", core["x"][1] - core["x"][0], 1250)
    close("1250x555_partial_core_depth_mm", core["y"][1] - core["y"][0], 555)
    close("1250x555_partial_core_working_aisle_mm", partial_core["working_aisle_depth_mm"], 1067)
    equal(
        "1250x555_core_has_no_full_size_fridge",
        any("No full-size refrigerator" in item for item in partial_core["limitations"]),
        True,
    )

    # AV and sport remain mode-dependent reservations, not passed designs.
    av_east = candidate["av_alternative_review"]
    screen_block = av_east["kitchen_front_covered_while_screen_down"]
    close("east_screen_prep_front_covered_mm", screen_block["prep_module_y_overlap_mm"], 600)
    close("east_screen_fridge_front_covered_mm", screen_block["refrigerator_module_y_overlap_mm"], 600)
    equal("east_screen_kitchen_off_limits_in_cinema", "KITCHEN MUST BE OFF-LIMITS IN CINEMA MODE" in screen_block["kitchen_access"], True)

    av = candidate["AV"]
    central_screen = av["central_aisle_screen_candidate"]
    close("central_screen_remaining_kitchen_clearance_mm", central_screen["screen_to_K2_cabinet_front_clearance_mm"], 940)
    close("central_screen_reduction_from_K2_aisle_mm", central_screen["base_K2_aisle_width_mm"] - central_screen["screen_to_K2_cabinet_front_clearance_mm"], 127)
    equal("nonblocking_screen_found_for_control_sofa", av["same_control_sofa_nonblocking_screen_found"], False)

    sport = candidate["sports"]
    close("shared_sports_strip_area_m2", sport["area_m2"], 2.5608)
    equal("safe_trainer_use_confirmed", "SAFE TRAINER USE CONFIRMED" in sport["status"], False)

    # Preserve the model's intentionally empty furniture / equipment arrays.
    equal("furniture_array_remains_empty", model.get("furniture") == [], True)
    equal("lights_sockets_switches_remain_empty", all(model.get(k) == [] for k in ("lights", "sockets", "switches")), True)

    failed = [check for check in checks if not check["passed"]]
    report = {
        "project": "GOSTINKA_20_2",
        "audit": "planning_reservations",
        "status": "PARTIAL_SCENARIO_AUDIT",
        "arithmetic_consistency_passed": not failed,
        "source_file": args.config.as_posix(),
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "candidate": "coordinated_layout_candidate_03.full_K2_vs_rotated_desk_comparison.owner_control_sofa_full_K2_desk_search",
        "owner_approval": "NOT OWNER APPROVED",
        "checks": checks,
        "desk_options": desk_metrics,
        "route": {
            "status": route["status"],
            "modes": sorted(route_modes.keys()),
            "route_guest_mattress_overlap_m2": rounded(route_mat_overlap),
            "guest_mattress_shared_aisle_overlap_m2": rounded(intersection_mm2(mattress, aisle) / 1_000_000),
            "limitations": route["limitations"],
        },
        "north_shift_partial_core": {
            "status": shifted["status"],
            "core_status": partial_core["status"],
            "core_bounds_owner_mm": partial_core["bounds_owner_mm"],
            "core_limits": partial_core["limitations"],
        },
        "av_status": {
            "east_screen_down_blocks_prep_and_fridge": True,
            "central_screen_kitchen_clearance_mm": central_screen["screen_to_K2_cabinet_front_clearance_mm"],
            "same_control_sofa_nonblocking_screen_found": av["same_control_sofa_nonblocking_screen_found"],
        },
        "sports_status": {
            "status": sport["status"],
            "shared_area_m2": sport["area_m2"],
            "availability": sport["availability"],
        },
        "limitations": [
            "The 25-mm placement-search counts are read from apartment.yaml; this script does not replay the full search algorithm.",
            "All recomputed intersections and clearances use static axis-aligned rectangles, not curved door-leaf sweeps or moving mechanisms.",
            "The 700-mm path assumes both doors are fully open; its 5-mm south endpoint is a threshold endpoint, not a standing area.",
            "The guest mattress is intentionally crossed only in guest-night mode under DEC-G20-GUEST-PASS-001; work and cooking are off in that mode.",
            "No ergonomic, fire/egress-code, accessibility, structural, plumbing, electrical, projector-optics, or product-kinematics approval is produced.",
            "The sofa's eastward deployment from the west-side folded body is an unresolved model-dependent assumption.",
            "The full K2 scenario is a candidate only; the 800x800 desk loses 33.3% of the 1200x800 worktop area. The 800x1200 alternative is fragile with 0-mm mattress edge clearance and 30-mm south-boundary reserve.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Planning reservation arithmetic audit: {'PASS' if not failed else 'FAIL'}")
    print(f"Checks: {len(checks) - len(failed)}/{len(checks)} passed")
    print(f"Source SHA-256: {report['source_sha256']}")
    print(f"Report: {args.out}")
    if failed:
        for item in failed:
            print(f"FAILED: {item['name']} actual={item['actual']!r} expected={item['expected']!r}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
