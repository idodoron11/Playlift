"""CLI tests for main.py commands."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from click.testing import CliRunner, Result

from main import cli
from playlists.deezer_playlist import DeezerPlaylist

SPOTIFY_SOURCE_URL = "https://open.spotify.com/playlist/2eAFY1vlZIAJgvXqNVxWTw"
DEEZER_PLAYLIST_ID = "15400269203"
DEEZER_PLAYLIST_URL = f"https://www.deezer.com/en/playlist/{DEEZER_PLAYLIST_ID}"
MATCHED_TRACK_ID = "3135556"
CLICK_USAGE_ERROR_EXIT_CODE = 2


def _run_deezer_sync(destination: str) -> tuple[MagicMock, Result]:
    """Run ``deezer sync`` into *destination* with one matched track; return the fake client and result."""
    deezer_client = MagicMock()
    deezer_client.gw.get_playlist_tracks.return_value = []
    matched_track = MagicMock(track_id=MATCHED_TRACK_ID)

    with (
        patch("main.get_deezer_client", return_value=deezer_client),
        patch("main.get_spotify_client"),
        patch("main.resolve_source"),
        patch.object(DeezerPlaylist, "track_matcher"),
        patch("main.resolve_matches", return_value=[matched_track]),
    ):
        result = CliRunner().invoke(
            cli, ["deezer", "sync", "--source", SPOTIFY_SOURCE_URL, "--destination", destination]
        )
    return deezer_client, result


class TestDeezerSyncDestination:
    @pytest.mark.parametrize("destination", [DEEZER_PLAYLIST_URL, DEEZER_PLAYLIST_ID], ids=["url", "bare_id"])
    def test_deezer_sync_destination_url_or_id_syncs_by_numeric_id(self, destination: str) -> None:
        deezer_client, result = _run_deezer_sync(destination)

        assert result.exit_code == 0, result.output
        deezer_client.gw.add_songs_to_playlist.assert_called_once_with(DEEZER_PLAYLIST_ID, [MATCHED_TRACK_ID])

    def test_deezer_sync_unrecognised_destination_fails_with_usage_error(self) -> None:
        deezer_client, result = _run_deezer_sync("not-a-playlist")

        assert result.exit_code == CLICK_USAGE_ERROR_EXIT_CODE, result.output
        deezer_client.gw.add_songs_to_playlist.assert_not_called()
