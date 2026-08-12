#!/usr/bin/env python3
"""Compare the established detector with scan-level multi-depth events.

Both runs use the same exported world-frame PCDs, odometry, clustering, and
tracker settings. The experimental half is a bounded M-detector adaptation,
not a reproduction: exported sessions have one timestamp per registered scan
rather than the point timestamps needed by the original point-stream method.
"""
import argparse
import json
import sys
import time
from dataclasses import asdict, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from offline_pipeline import PipelineParams, run_pipeline, write_tracks_csv  # noqa: E402


def summarize(track_rows, frame_summaries, elapsed_s):
    measured_rows = [
        row for row in track_rows if row["status"] != "coasting"]
    moved_counts = [len(frame["moved"]) for frame in frame_summaries]
    diagnostics = [
        frame["multi_depth_events"] for frame in frame_summaries
        if "multi_depth_events" in frame
    ]
    summary = {
        "frames": len(frame_summaries),
        "runtime_s": elapsed_s,
        "mean_runtime_ms_per_frame": (
            elapsed_s * 1000.0 / len(frame_summaries)
            if frame_summaries else None
        ),
        "moved_points_total": sum(moved_counts),
        "moved_points_mean_per_frame": (
            sum(moved_counts) / len(moved_counts) if moved_counts else 0.0),
        "moved_points_max_frame": max(moved_counts, default=0),
        "confirmed_track_ids": sorted({
            row["track_id"] for row in track_rows}),
        "distinct_confirmed_tracks": len({
            row["track_id"] for row in track_rows}),
        "measured_confirmed_rows": len(measured_rows),
        "first_confirmed_frame": min(
            (row["frame"] for row in measured_rows), default=None),
    }
    if diagnostics:
        summary["multi_depth_events"] = {
            key: {
                "total": sum(item[key] for item in diagnostics),
                "max_frame": max(item[key] for item in diagnostics),
            }
            for key in (
                "crossing_candidates",
                "receding_candidates",
                "approaching_candidates",
                "map_rejected_candidates",
                "seed_events",
                "recovered_events",
            )
        }
    return summary


def build_parser():
    defaults = PipelineParams()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session_dir", type=Path)
    parser.add_argument(
        "--output-dir", type=Path,
        help="default: output/<session-name>-multi-depth-comparison")
    parser.add_argument("--voxel", type=float, default=defaults.voxel_size)
    parser.add_argument(
        "--change-threshold", type=float,
        default=defaults.change_threshold)
    parser.add_argument(
        "--cluster-eps", type=float, default=defaults.cluster_eps)
    parser.add_argument(
        "--cluster-min-points", type=int,
        default=defaults.cluster_min_points)
    parser.add_argument(
        "--min-cluster-height", type=float,
        default=defaults.min_cluster_height)
    parser.add_argument("--min-hits", type=int, default=defaults.min_hits)
    parser.add_argument(
        "--max-missed-frames", type=int,
        default=defaults.max_missed_frames)
    parser.add_argument(
        "--history-images", type=int,
        default=defaults.multi_depth_history_images)
    parser.add_argument(
        "--minimum-history-images", type=int,
        default=defaults.multi_depth_minimum_history_images)
    parser.add_argument(
        "--azimuth-bins", type=int,
        default=defaults.multi_depth_azimuth_bins)
    parser.add_argument(
        "--elevation-bins", type=int,
        default=defaults.multi_depth_elevation_bins)
    parser.add_argument(
        "--neighbor-pixels", type=int,
        default=defaults.multi_depth_neighbor_pixels)
    parser.add_argument(
        "--depth-tolerance", type=float,
        default=defaults.multi_depth_tolerance)
    parser.add_argument(
        "--crossing-min-images", type=int,
        default=defaults.multi_depth_crossing_min_images)
    parser.add_argument(
        "--parallel-images", type=int,
        default=defaults.multi_depth_parallel_images)
    parser.add_argument(
        "--parallel-min-step", type=float,
        default=defaults.multi_depth_parallel_min_step)
    parser.add_argument(
        "--map-history-images", type=int,
        default=defaults.multi_depth_map_history_images)
    parser.add_argument(
        "--map-consistency-distance", type=float,
        default=defaults.multi_depth_map_consistency_distance)
    parser.add_argument(
        "--event-voxel-size", type=float,
        default=defaults.multi_depth_event_voxel_size)
    return parser


def _validate_args(parser, args):
    positive = {
        "voxel": args.voxel,
        "cluster_eps": args.cluster_eps,
        "cluster_min_points": args.cluster_min_points,
        "min_hits": args.min_hits,
        "history_images": args.history_images,
        "minimum_history_images": args.minimum_history_images,
        "azimuth_bins": args.azimuth_bins,
        "elevation_bins": args.elevation_bins,
        "crossing_min_images": args.crossing_min_images,
        "parallel_images": args.parallel_images,
        "map_history_images": args.map_history_images,
        "event_voxel_size": args.event_voxel_size,
    }
    if any(value <= 0 for value in positive.values()):
        parser.error("positive count and distance arguments must exceed zero")
    nonnegative = {
        "change_threshold": args.change_threshold,
        "min_cluster_height": args.min_cluster_height,
        "max_missed_frames": args.max_missed_frames,
        "neighbor_pixels": args.neighbor_pixels,
        "depth_tolerance": args.depth_tolerance,
        "parallel_min_step": args.parallel_min_step,
        "map_consistency_distance": args.map_consistency_distance,
    }
    if any(value < 0 for value in nonnegative.values()):
        parser.error("non-negative arguments cannot be below zero")
    if args.parallel_images < 2:
        parser.error("parallel-images must be at least 2")
    if args.minimum_history_images > args.history_images:
        parser.error("minimum-history-images cannot exceed history-images")
    if args.crossing_min_images > args.history_images:
        parser.error("crossing-min-images cannot exceed history-images")
    if args.parallel_images > args.history_images:
        parser.error("parallel-images cannot exceed history-images")


def run_timed(session_dir, params):
    started = time.perf_counter()
    tracks, frames = run_pipeline(session_dir, params)
    return tracks, frames, time.perf_counter() - started


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    _validate_args(parser, args)

    output_dir = args.output_dir or (
        Path("output") / f"{args.session_dir.name}-multi-depth-comparison")
    baseline_params = replace(
        PipelineParams(),
        voxel_size=args.voxel,
        change_threshold=args.change_threshold,
        cluster_eps=args.cluster_eps,
        cluster_min_points=args.cluster_min_points,
        min_cluster_height=args.min_cluster_height,
        min_hits=args.min_hits,
        max_missed_frames=args.max_missed_frames,
    )
    experimental_params = replace(
        baseline_params,
        use_multi_depth_events=True,
        multi_depth_history_images=args.history_images,
        multi_depth_minimum_history_images=args.minimum_history_images,
        multi_depth_azimuth_bins=args.azimuth_bins,
        multi_depth_elevation_bins=args.elevation_bins,
        multi_depth_neighbor_pixels=args.neighbor_pixels,
        multi_depth_tolerance=args.depth_tolerance,
        multi_depth_crossing_min_images=args.crossing_min_images,
        multi_depth_parallel_images=args.parallel_images,
        multi_depth_parallel_min_step=args.parallel_min_step,
        multi_depth_map_history_images=args.map_history_images,
        multi_depth_map_consistency_distance=(
            args.map_consistency_distance),
        multi_depth_event_voxel_size=args.event_voxel_size,
    )

    baseline_tracks, baseline_frames, baseline_elapsed = run_timed(
        args.session_dir, baseline_params)
    experimental_tracks, experimental_frames, experimental_elapsed = (
        run_timed(args.session_dir, experimental_params))
    report = {
        "session": str(args.session_dir),
        "interpretation": (
            "Screening comparison only: the scan-level adaptation does not "
            "reproduce point-stream timing, and recorded sessions have no "
            "pointwise moving-object ground truth."
        ),
        "baseline": summarize(
            baseline_tracks, baseline_frames, baseline_elapsed),
        "multi_depth_events": summarize(
            experimental_tracks, experimental_frames,
            experimental_elapsed),
        "shared_pipeline_parameters": {
            key: value for key, value in asdict(baseline_params).items()
            if not key.startswith("multi_depth_")
        },
        "multi_depth_parameters": {
            key: value for key, value in asdict(experimental_params).items()
            if key.startswith("multi_depth_")
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    write_tracks_csv(baseline_tracks, output_dir / "baseline_tracks.csv")
    write_tracks_csv(
        experimental_tracks, output_dir / "multi_depth_tracks.csv")
    with (output_dir / "summary.json").open("w") as handle:
        json.dump(report, handle, indent=2)
    print(json.dumps(report, indent=2))
    print(f"wrote comparison to {output_dir}")


if __name__ == "__main__":
    main()
