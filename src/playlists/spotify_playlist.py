import logging
import re
from collections.abc import Iterable
from typing import Any

import spotipy

from matchers.spotify_matcher import SpotifyMatcher
from playlists import Playlist, SyncTarget
from tracks import Track
from tracks.spotify_track import SpotifyTrack

logger = logging.getLogger(__name__)

# Share links from the Spotify app can carry a locale segment, e.g.
# https://open.spotify.com/intl-he/playlist/<id>, which spotipy does not accept.
_LOCALE_SEGMENT = re.compile(r"(?<=open\.spotify\.com/)intl-[A-Za-z-]+/")


def normalise_playlist_ref(value: str) -> str:
    """Return *value* in a form spotipy's ID parser accepts.

    Strips surrounding whitespace and quotes, and drops the ``intl-xx`` locale
    segment from open.spotify.com share links.
    """
    value = value.strip().strip("\"'").strip()
    return _LOCALE_SEGMENT.sub("", value)


class SpotifyPlaylist(Playlist, SyncTarget):
    def __init__(  # type: ignore[no-any-unimported]  # spotipy ships no type stubs
        self,
        playlist_url: str | None = None,
        data: dict[str, Any] | None = None,
        *,
        client: spotipy.Spotify | None = None,
    ):
        if client is None:
            raise ValueError("client must be provided")
        self._client = client
        self._id = self._client._get_id("playlist", normalise_playlist_ref(playlist_url or ""))
        self._data: dict[str, Any] | None = data
        if self._data and self._data["id"] != self._id:
            raise ValueError("The data object does not match the track id")
        self._tracks: list[SpotifyTrack] = []

    def _load_data(self) -> None:
        self._data = self._client.playlist(self.playlist_id)
        self._tracks = []
        api_tracks = self._data["tracks"]
        while api_tracks:
            for api_track in api_tracks["items"]:
                track_data = api_track.get("track")
                if not track_data or not track_data.get("id"):
                    logger.warning("Skipping unavailable track in playlist %s", self.playlist_id)
                    continue
                self._tracks.append(SpotifyTrack(track_data["id"], data=track_data, client=self._client))
            if not api_tracks.get("next"):
                break
            api_tracks = self._client.next(api_tracks)

    @classmethod
    def create(  # type: ignore[no-any-unimported]  # spotipy ships no type stubs
        cls, playlist_name: str, public: bool = False, *, client: spotipy.Spotify | None = None
    ) -> "SpotifyPlaylist":
        if client is None:
            raise ValueError("client must be provided")
        user_id = client.current_user()["id"]
        playlist_resp = client.user_playlist_create(user_id, playlist_name, public=public)
        playlist_id = playlist_resp["id"]
        return cls(playlist_id, client=client)

    @classmethod
    def create_from_another_playlist(  # type: ignore[no-any-unimported]  # spotipy ships no type stubs
        cls,
        playlist_name: str,
        matched_tracks: list[Track],
        public: bool = False,
        *,
        client: spotipy.Spotify,
    ) -> "SpotifyPlaylist":
        if client is None:
            raise ValueError("client must be provided")
        new_playlist = cls.create(playlist_name, public=public, client=client)
        new_playlist.add_tracks(matched_tracks)  # type: ignore[arg-type]  # list[Track] contains SpotifyTrack instances at runtime
        return new_playlist

    def import_tracks(self, tracks: Iterable[Track]) -> None:
        self.add_tracks(list(tracks))  # type: ignore[arg-type]  # list[Track] contains SpotifyTrack instances at runtime

    @property
    def tracks(self) -> list[SpotifyTrack]:
        if not self._data:
            self._load_data()
        return self._tracks

    @property
    def playlist_id(self) -> str:
        return str(self._id)

    @property
    def name(self) -> str:
        return str(self.data["name"])

    @property
    def data(self) -> dict[str, Any]:
        if not self._data:
            self._load_data()
        assert self._data is not None
        return self._data

    def clear(self) -> None:
        self.remove_track(list(self.tracks))

    def remove_track(self, tracks: list[SpotifyTrack]) -> None:  # type: ignore[override]  # narrowed type is safe in practice
        try:
            for start in range(0, len(tracks), 100):
                end = min(len(tracks), start + 100)
                chunk = (track.track_id for track in tracks[start:end])
                self._client.playlist_remove_all_occurrences_of_items(self.playlist_id, chunk)
        finally:
            self._data = None

    def add_tracks(self, tracks: list[SpotifyTrack]) -> None:  # type: ignore[override]  # narrowed type is safe in practice
        try:
            for start in range(0, len(tracks), 100):
                end = min(len(tracks), start + 100)
                chunk = (track.track_id for track in tracks[start:end])
                self._client.playlist_add_items(self.playlist_id, chunk)
        finally:
            self._data = None

    @staticmethod
    def track_matcher() -> SpotifyMatcher:
        return SpotifyMatcher.get_instance()  # type: ignore[return-value]

    def __eq__(self, other: object) -> bool:
        if self is other:
            return True
        if not isinstance(other, self.__class__):
            return False
        return self.playlist_id == other.playlist_id

    def __hash__(self) -> int:
        return hash(self.playlist_id)
