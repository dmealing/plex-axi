"""Frozen case list for the Blood vs Python parity suite.

Written before implementing the Blood port so the denominator is fixed in
advance. Every case that compares Blood against Python asserts byte-for-byte
stdout, stderr, exit status, and HTTP request compatibility (same paths and
query parameters, in no larger number).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ParityCase:
    """One Python-vs-Blood comparison case."""

    id: str
    argv: tuple[str, ...]
    server_mode: str = "default"
    env_mode: str = "configured"
    normalize_bin: bool = False
    check_requests: bool = True
    extra_env: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class RefusalCase:
    """One left-out command or flag that Blood must refuse without contacting the server."""

    id: str
    argv: tuple[str, ...]
    expect_code: str = "UNSUPPORTED"


# ------------------------------------------------------------------ live parity
# Server modes supported by the 127.0.0.1 stand-in server:
#   default       - conftest.FakePlex() with default fixtures
#   empty_lib     - FakePlex with no tracks/albums/artists/playlists/sessions/tags
#   empty_pl      - FakePlex with one empty audio playlist (id=501, items=[])
#   spartan       - FakePlex(spartan=True)
#   date_only     - FakePlex(fields=DATE_ONLY_FIELDS)
#   ungrouping    - FakePlex(groupable=False)
#   no_analysis   - FakePlex(analysis=False)
#   multi_section - FakePlex(music_sections=2)
#   no_music      - FakePlex with only the video library section
#   perf_ignored  - FakePlex(performer_field="ignored")
#   no_album_year   - FakePlex advertising no album.year field
#   no_track_rating - FakePlex advertising no track.userRating field
#   no_genre_filter - FakePlex offering no artist genre filter
#   no_greater_than - filter metadata without the integer `>>=` operator
#   accented        - the Jazz genre and the music section renamed with non-ASCII capitals
#   wrong_token   - FakePlex rejecting TOKEN with 401 invalid
#   expired_token - FakePlex rejecting TOKEN with 401 expired
#   refused       - closed 127.0.0.1 port (ECONNREFUSED)
#   timeout       - stand-in server sleeps longer than --timeout 0.2
#   fault_503     - stand-in server answers 503 Service Unavailable
#   fault_404     - stand-in server answers 404 on /
#   fault_empty   - stand-in server answers 200 with empty body on /
#   fault_html    - stand-in server answers 200 with HTML on /
#   api_empty     - stand-in server answers 200 with empty body on /empty/path

LIVE_PARITY_CASES: tuple[ParityCase, ...] = (
    # ---- version & global help ----
    ParityCase("version-long", ("--version",), check_requests=False),
    ParityCase("version-short-v", ("-v",), check_requests=False),
    ParityCase("version-short-V", ("-V",), check_requests=False),
    ParityCase("root-help-json", ("--help", "--json"), check_requests=False),
    ParityCase("root-help-human", ("--help", "--human"), check_requests=False),
    ParityCase("search-help-json", ("search", "--help", "--json"), check_requests=False),
    ParityCase(
        "conflict-json-human",
        ("search", "--artist", "x", "--json", "--human"),
        check_requests=False,
    ),
    # ---- home (bare invocation) ----
    ParityCase("home-normal", (), normalize_bin=True),
    ParityCase("home-json", ("--json",), normalize_bin=True),
    ParityCase("home-human", ("--human",), normalize_bin=True),
    ParityCase(
        "home-unconfigured", (), env_mode="unconfigured", normalize_bin=True, check_requests=False
    ),
    ParityCase("home-no-analysis", (), server_mode="no_analysis", normalize_bin=True),
    ParityCase("home-empty-library", (), server_mode="empty_lib", normalize_bin=True),
    ParityCase("home-bad-flag", ("--nosuch",), check_requests=False),
    ParityCase("home-refused", (), server_mode="refused", normalize_bin=True, check_requests=False),
    # ---- search ----
    ParityCase("search-artist", ("search", "--artist", "Example Artist")),
    ParityCase("search-artist-no-group", ("search", "--artist", "Example Artist", "--no-group")),
    ParityCase(
        "search-artist-album-type", ("search", "--artist", "Example Artist", "--type", "album")
    ),
    ParityCase("search-artist-type-artist", ("search", "--artist", "Example", "--type", "artist")),
    ParityCase("search-track", ("search", "--track", "Example Track")),
    ParityCase("search-album", ("search", "--album", "Example Album")),
    ParityCase("search-artist-key", ("search", "--artist-key", "100")),
    ParityCase("search-album-key", ("search", "--album-key", "110", "--no-group")),
    ParityCase("search-genre", ("search", "--genre", "Jazz")),
    ParityCase("search-mood", ("search", "--mood", "Mellow")),
    ParityCase("search-style-artist", ("search", "--style", "Cool Jazz", "--type", "artist")),
    ParityCase("search-year", ("search", "--year", "1977")),
    ParityCase("search-rated-min-4", ("search", "--rated-min", "4")),
    ParityCase(
        "search-rated-min-0-with-artist",
        ("search", "--artist", "Example Artist", "--rated-min", "0"),
    ),
    ParityCase("search-rated-min-0-alone", ("search", "--rated-min", "0"), check_requests=False),
    ParityCase("search-query", ("search", "--query", "Example")),
    ParityCase("search-empty-no-nearest", ("search", "--artist", "Zzzqqq Nobody")),
    ParityCase("search-empty-with-nearest", ("search", "--track", "Example Trackk")),
    ParityCase(
        "search-fields",
        ("search", "--artist", "Example Artist", "--fields", "key,title,year,rating,added"),
    ),
    ParityCase("search-sort", ("search", "--artist", "Example Artist", "--sort", "addedAt:desc")),
    ParityCase("search-json", ("search", "--artist", "Example Artist", "--json")),
    ParityCase("search-human", ("search", "--artist", "Example Artist", "--human")),
    ParityCase("search-error-json", ("search", "--nosuch", "x", "--json"), check_requests=False),
    ParityCase(
        "search-ungrouping", ("search", "--artist", "Example Artist"), server_mode="ungrouping"
    ),
    ParityCase(
        "search-performer-ignored",
        ("search", "--artist", "Example Artist"),
        server_mode="perf_ignored",
    ),
    ParityCase(
        "search-multi-section-ambiguous",
        ("search", "--artist", "Example Artist"),
        server_mode="multi_section",
    ),
    ParityCase(
        "search-multi-section-selected",
        ("--section", "3", "search", "--artist", "Example Artist"),
        server_mode="multi_section",
    ),
    ParityCase(
        "search-no-music-section", ("search", "--artist", "Example Artist"), server_mode="no_music"
    ),
    # ---- filter fields and operators the server does not advertise ----
    ParityCase("search-unknown-field", ("search", "--year", "1977"), server_mode="no_album_year"),
    ParityCase(
        "search-field-from-another-type",
        ("search", "--rated-min", "4"),
        server_mode="no_track_rating",
    ),
    ParityCase(
        "search-unknown-tag-filter", ("search", "--genre", "Jazz"), server_mode="no_genre_filter"
    ),
    ParityCase("genres-unknown-filter", ("genres",), server_mode="no_genre_filter"),
    ParityCase(
        "search-unknown-operator", ("search", "--rated-min", "4"), server_mode="no_greater_than"
    ),
    ParityCase(
        "search-query-spellings-sorted", ("search", "--query", "Don't", "--sort", "addedAt")
    ),
    # ---- case folding beyond ASCII ----
    ParityCase(
        "search-genre-non-ascii", ("search", "--genre", "électronique"), server_mode="accented"
    ),
    ParityCase(
        "search-section-non-ascii",
        ("--section", "éxample music", "search", "--artist", "Example Artist"),
        server_mode="accented",
    ),
    # ---- pick ----
    ParityCase("pick-normal", ("pick",)),
    ParityCase("pick-rated-min-limit", ("pick", "--rated-min", "4", "--limit", "2")),
    ParityCase(
        "pick-combined", ("pick", "--genre", "Jazz", "--not-played-since", "30d", "--exclude-live")
    ),
    ParityCase(
        "pick-artist-mood-style",
        ("pick", "--artist", "Example Artist", "--mood", "Mellow", "--style", "Cool Jazz"),
    ),
    ParityCase("pick-empty", ("pick", "--artist", "Zzzqqq Nobody")),
    ParityCase("pick-json", ("pick", "--rated-min", "4", "--limit", "2", "--json")),
    ParityCase("pick-human", ("pick", "--rated-min", "4", "--limit", "2", "--human")),
    ParityCase("pick-bad-flag", ("pick", "--nosuch", "x"), check_requests=False),
    ParityCase(
        "pick-spartan",
        ("pick", "--not-played-since", "30d", "--exclude-live"),
        server_mode="spartan",
    ),
    ParityCase("pick-date-only", ("pick", "--not-played-since", "30d"), server_mode="date_only"),
    ParityCase(
        "pick-absolute-date",
        ("pick", "--not-played-since", "2024-01-01"),
        extra_env={"TZ": "America/New_York"},
    ),
    ParityCase(
        "pick-absolute-date-only",
        ("pick", "--not-played-since", "2023-11-15"),
        server_mode="date_only",
        extra_env={"TZ": "Asia/Tokyo"},
    ),
    ParityCase("pick-impossible-date", ("pick", "--not-played-since", "2024-13-45")),
    ParityCase("pick-ungrouping", ("pick", "--artist", "Example Artist"), server_mode="ungrouping"),
    # ---- genres / moods / styles ----
    ParityCase("genres-normal", ("genres",)),
    ParityCase("genres-limit-1", ("genres", "--limit", "1")),
    ParityCase("genres-empty", ("genres",), server_mode="empty_lib"),
    ParityCase("genres-json", ("genres", "--json")),
    ParityCase("genres-human", ("genres", "--human")),
    ParityCase("genres-bad-flag", ("genres", "--nosuch", "x"), check_requests=False),
    ParityCase("moods-normal", ("moods",)),
    ParityCase("moods-artist", ("moods", "--type", "artist")),
    ParityCase("moods-album-empty", ("moods", "--type", "album")),
    ParityCase("moods-json", ("moods", "--json")),
    ParityCase("moods-human", ("moods", "--human")),
    ParityCase("moods-bad-flag", ("moods", "--nosuch", "x"), check_requests=False),
    ParityCase("styles-normal", ("styles",)),
    ParityCase("styles-empty", ("styles",), server_mode="empty_lib"),
    ParityCase("styles-json", ("styles", "--json")),
    ParityCase("styles-human", ("styles", "--human")),
    ParityCase("styles-bad-flag", ("styles", "--nosuch", "x"), check_requests=False),
    # ---- track / album / artist ----
    ParityCase("track-normal", ("track", "111")),
    ParityCase("track-check-files", ("track", "111", "--check-files")),
    ParityCase("track-local-unanalysed", ("track", "122")),
    ParityCase("track-compilation", ("track", "311")),
    ParityCase("track-media-id", ("track", "plex://0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f/111")),
    ParityCase("track-json", ("track", "111", "--json")),
    ParityCase("track-human", ("track", "111", "--human")),
    ParityCase("track-bad-flag", ("track", "111", "--nosuch"), check_requests=False),
    ParityCase("track-not-found", ("track", "999999")),
    ParityCase("album-normal", ("album", "110")),
    ParityCase("album-json", ("album", "110", "--json")),
    ParityCase("album-human", ("album", "110", "--human")),
    ParityCase("album-bad-flag", ("album", "110", "--nosuch"), check_requests=False),
    ParityCase("album-not-found", ("album", "999999")),
    ParityCase("artist-normal", ("artist", "100")),
    ParityCase("artist-json", ("artist", "100", "--json")),
    ParityCase("artist-human", ("artist", "100", "--human")),
    ParityCase("artist-bad-flag", ("artist", "100", "--nosuch"), check_requests=False),
    ParityCase("artist-not-found", ("artist", "999999")),
    # ---- similar ----
    ParityCase("similar-normal", ("similar", "111")),
    ParityCase("similar-max-distance", ("similar", "111", "--max-distance", "0.1", "--limit", "5")),
    ParityCase("similar-fields", ("similar", "111", "--fields", "distance,key,title,artist")),
    ParityCase("similar-empty", ("similar", "122")),
    ParityCase("similar-json", ("similar", "111", "--json")),
    ParityCase("similar-human", ("similar", "111", "--human")),
    ParityCase("similar-bad-flag", ("similar", "111", "--nosuch"), check_requests=False),
    ParityCase("similar-not-found", ("similar", "999999")),
    # ---- recent ----
    ParityCase("recent-normal", ("recent",)),
    ParityCase("recent-tracks-limit-2", ("recent", "--type", "track", "--limit", "2")),
    ParityCase("recent-artists", ("recent", "--type", "artist")),
    ParityCase("recent-empty", ("recent",), server_mode="empty_lib"),
    ParityCase("recent-json", ("recent", "--json")),
    ParityCase("recent-human", ("recent", "--human")),
    ParityCase("recent-bad-flag", ("recent", "--nosuch"), check_requests=False),
    # ---- playlist (list & show) ----
    ParityCase("playlist-default-list", ("playlist",)),
    ParityCase("playlist-list-fields", ("playlist", "list", "--fields", "key,title,items")),
    ParityCase("playlist-list-empty", ("playlist",), server_mode="empty_lib"),
    ParityCase("playlist-list-json", ("playlist", "--json")),
    ParityCase("playlist-list-human", ("playlist", "--human")),
    ParityCase("playlist-list-bad-flag", ("playlist", "list", "--nosuch"), check_requests=False),
    ParityCase("playlist-show-key", ("playlist", "show", "501")),
    ParityCase("playlist-show-smart", ("playlist", "show", "Example Smart Playlist")),
    ParityCase("playlist-show-limit-1", ("playlist", "show", "501", "--limit", "1")),
    ParityCase("playlist-show-empty", ("playlist", "show", "501"), server_mode="empty_pl"),
    ParityCase("playlist-show-json", ("playlist", "show", "501", "--json")),
    ParityCase("playlist-show-human", ("playlist", "show", "501", "--human")),
    ParityCase(
        "playlist-show-bad-flag", ("playlist", "show", "501", "--nosuch"), check_requests=False
    ),
    ParityCase("playlist-show-not-found", ("playlist", "show", "No Such Playlist")),
    # ---- sessions ----
    ParityCase("sessions-normal", ("sessions",)),
    ParityCase("sessions-fields", ("sessions", "--fields", "key,title,artist,device,state")),
    ParityCase("sessions-empty", ("sessions",), server_mode="empty_lib"),
    ParityCase("sessions-json", ("sessions", "--json")),
    ParityCase("sessions-human", ("sessions", "--human")),
    ParityCase("sessions-bad-flag", ("sessions", "--nosuch"), check_requests=False),
    # ---- api ----
    ParityCase("api-root", ("api", "/")),
    ParityCase("api-get-sections", ("api", "GET", "/library/sections")),
    ParityCase("api-metadata-depth-1", ("api", "/library/metadata/111", "--depth", "1")),
    ParityCase("api-metadata-full", ("api", "/library/metadata/111", "--full")),
    ParityCase("api-sessions", ("api", "/status/sessions")),
    ParityCase("api-query-flag", ("api", "/library/sections/3/all", "--query", "type=10")),
    ParityCase("api-myplex-redacts-credential", ("api", "/myplex/account")),
    ParityCase("api-empty-response", ("api", "/empty/path"), server_mode="api_empty"),
    ParityCase("api-json", ("api", "/library/sections", "--json")),
    ParityCase("api-human", ("api", "/library/sections", "--human")),
    ParityCase("api-bad-flag", ("api", "/", "--nosuch"), check_requests=False),
    ParityCase("api-not-found", ("api", "/no/such/path")),
    # ---- doctor ----
    ParityCase("doctor-normal", ("doctor",)),
    ParityCase("doctor-no-analysis", ("doctor",), server_mode="no_analysis"),
    ParityCase("doctor-unconfigured", ("doctor",), env_mode="unconfigured", check_requests=False),
    ParityCase("doctor-json", ("doctor", "--json")),
    ParityCase("doctor-human", ("doctor", "--human")),
    ParityCase("doctor-bad-flag", ("doctor", "--nosuch"), check_requests=False),
    # ---- context ----
    ParityCase("context-configured", ("context",), normalize_bin=True, check_requests=False),
    ParityCase(
        "context-unconfigured",
        ("context",),
        env_mode="unconfigured",
        normalize_bin=True,
        check_requests=False,
    ),
    ParityCase("context-json", ("context", "--json"), normalize_bin=True, check_requests=False),
    ParityCase("context-human", ("context", "--human"), normalize_bin=True, check_requests=False),
    ParityCase("context-bad-flag", ("context", "--nosuch"), check_requests=False),
    # ---- connection & transport errors ----
    ParityCase(
        "conn-wrong-token-search",
        ("search", "--artist", "Example Artist"),
        server_mode="wrong_token",
    ),
    ParityCase("conn-wrong-token-doctor", ("doctor",), server_mode="wrong_token"),
    ParityCase(
        "conn-expired-token-search",
        ("search", "--artist", "Example Artist"),
        server_mode="expired_token",
    ),
    ParityCase(
        "conn-refused-search",
        ("search", "--artist", "Example Artist"),
        server_mode="refused",
        check_requests=False,
    ),
    ParityCase("conn-refused-doctor", ("doctor",), server_mode="refused", check_requests=False),
    ParityCase(
        "conn-timeout-search",
        ("--timeout", "0.2", "search", "--artist", "Example Artist"),
        server_mode="timeout",
        check_requests=False,
    ),
    ParityCase(
        "conn-timeout-doctor",
        ("--timeout", "0.2", "doctor"),
        server_mode="timeout",
        check_requests=False,
    ),
    ParityCase(
        "conn-fault-503",
        ("search", "--artist", "Example Artist"),
        server_mode="fault_503",
        check_requests=False,
    ),
    ParityCase(
        "conn-fault-404-root",
        ("search", "--artist", "Example Artist"),
        server_mode="fault_404",
        check_requests=False,
    ),
    ParityCase(
        "conn-fault-empty-root",
        ("search", "--artist", "Example Artist"),
        server_mode="fault_empty",
        check_requests=False,
    ),
    ParityCase(
        "conn-fault-html-root",
        ("search", "--artist", "Example Artist"),
        server_mode="fault_html",
        check_requests=False,
    ),
)

# Left-out commands and flags that Blood explicitly refuses without touching the server.
REFUSAL_CASES: tuple[RefusalCase, ...] = (
    RefusalCase("refuse-rate", ("rate", "111", "--stars", "4")),
    RefusalCase("refuse-playlist-create", ("playlist", "create", "Example New", "--key", "111")),
    RefusalCase("refuse-playlist-add", ("playlist", "add", "501", "--key", "111")),
    RefusalCase("refuse-playlist-remove", ("playlist", "remove", "501", "--key", "111")),
    RefusalCase("refuse-playlist-delete", ("playlist", "delete", "501")),
    RefusalCase("refuse-context-end", ("context", "end")),
    RefusalCase("refuse-setup-hooks", ("setup", "hooks")),
    RefusalCase("refuse-setup-status", ("setup", "status")),
    RefusalCase("refuse-setup-remove", ("setup", "remove")),
    RefusalCase("refuse-skill", ("skill",)),
    RefusalCase("refuse-skill-check", ("skill", "--check")),
    RefusalCase(
        "refuse-user-before-cmd",
        ("--user", "example-friend", "search", "--artist", "Example Artist"),
    ),
    RefusalCase(
        "refuse-user-after-cmd",
        ("search", "--artist", "Example Artist", "--user", "example-friend"),
    ),
)

# Reading-command golden files from tests/golden/ (77 total; excludes writes,
# setup, skill, --user, and playback-gate-enabled files).
EXCLUDED_GOLDEN_ENVS = frozenset({"writable", "playing", "writes-misset", "playback-misset"})
EXCLUDED_GOLDEN_TOP = frozenset({"rate", "setup", "skill", "--user"})
EXCLUDED_GOLDEN_PLAYLIST_SUBS = frozenset({"create", "add", "remove", "delete"})

#: Sentences a Blood help page words differently because it leaves the feature out.
GOLDEN_DEVIATIONS: dict[tuple[str, ...], tuple[tuple[str, str], ...]] = {
    ("context", "--help"): (
        (
            "`context end` is the session-end hook: it reads the hook's JSON payload on stdin, "
            "counts the plex-axi commands in the transcript it names -- command names only, never "
            "arguments -- and `context` then reports the last session in the same directory",
            "`context end` is left out of the Blood build and refused as UNSUPPORTED; `context` "
            "still reports the last session the Python hook recorded in the same directory",
        ),
    ),
}


def is_reading_golden(environment: str, argv: tuple[str, ...]) -> bool:
    """Whether one tests/golden case belongs to the reading-command surface."""
    if environment in EXCLUDED_GOLDEN_ENVS:
        return False
    if argv and argv[0] in EXCLUDED_GOLDEN_TOP:
        return False
    return not (
        len(argv) >= 2 and argv[0] == "playlist" and argv[1] in EXCLUDED_GOLDEN_PLAYLIST_SUBS
    )
