"""CLI tests for main.py commands."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from main import cli


class TestDeezerSyncDestination:
    def test_destination_playlist_url_is_synced_by_its_numeric_id(self) -> None:
        deezer_client = MagicMock()
        deezer_client.gw.get_playlist_tracks.return_value = []
        matched_track = MagicMock(track_id="3135556")

        with (
            patch("main.get_deezer_client", return_value=deezer_client),
            patch("main._build_playlist_factory"),
            patch("main.resolve_source"),
            patch("main.resolve_matches", return_value=[matched_track]),
        ):
            result = CliRunner().invoke(
                cli,
                [
                    "deezer",
                    "sync",
                    "--source",
                    "https://open.spotify.com/playlist/2eAFY1vlZIAJgvXqNVxWTw",
                    "--destination",
                    "https://www.deezer.com/en/playlist/15400269203",
                ],
            )

        assert result.exit_code == 0, result.output
        deezer_client.gw.add_songs_to_playlist.assert_called_once_with("15400269203", ["3135556"])
