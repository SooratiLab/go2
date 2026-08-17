from compare_pipelines import index_tracks_by_frame


def test_index_tracks_by_frame_preserves_ids_and_observations():
    tracks = {
        4: [{"frame": 2, "x": 1.0}, {"frame": 3, "x": 1.5}],
        9: [{"frame": 2, "x": -1.0}],
    }

    by_frame = index_tracks_by_frame(tracks)

    assert by_frame == {
        2: [(4, tracks[4][0]), (9, tracks[9][0])],
        3: [(4, tracks[4][1])],
    }
