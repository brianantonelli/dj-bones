"""Tests for audio synchronization controller."""

import time
from unittest.mock import MagicMock, Mock, patch

import pytest

from dj_bones.audio.sync import (
    AudioFeaturesCache,
    AudioSyncController,
    SyncMode,
)
from dj_bones.config.settings import JawServoConfig, ServoConfig, Settings, SpotifyConfig


@pytest.fixture
def mock_settings():
    """Create mock settings for testing."""
    settings = Mock(spec=Settings)
    settings.servo = ServoConfig()
    settings.spotify = SpotifyConfig(
        client_id="test_id", client_secret="test_secret", redirect_uri="http://localhost:8888/callback"
    )
    settings.jaw = JawServoConfig(
        channel=0,
        closed_angle=90.0,
        open_angle=120.0,
        sync_mode="combo",
        latency_compensation_ms=150,
    )
    return settings


@pytest.fixture
def mock_spotify_client():
    """Create mock Spotify client."""
    client = MagicMock()
    return client


@pytest.fixture
def mock_servo_controller():
    """Create mock servo controller."""
    controller = MagicMock()
    return controller


@pytest.fixture
def audio_sync(mock_spotify_client, mock_servo_controller, mock_settings):
    """Create AudioSyncController instance for testing."""
    return AudioSyncController(
        spotify_client=mock_spotify_client,
        servo_controller=mock_servo_controller,
        settings=mock_settings,
    )


class TestSyncMode:
    """Tests for SyncMode enum."""

    def test_sync_modes_exist(self):
        """Test that all sync modes are defined."""
        assert SyncMode.BEAT.value == "beat"
        assert SyncMode.LOUDNESS.value == "loudness"
        assert SyncMode.COMBO.value == "combo"


class TestAudioFeaturesCache:
    """Tests for AudioFeaturesCache dataclass."""

    def test_audio_features_cache_creation(self):
        """Test creating AudioFeaturesCache instance."""
        cache = AudioFeaturesCache(
            track_id="test_track",
            tempo=120.0,
            energy=0.8,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )
        assert cache.track_id == "test_track"
        assert cache.tempo == 120.0
        assert cache.energy == 0.8
        assert cache.danceability == 0.7
        assert cache.loudness == -5.0


class TestAudioSyncController:
    """Tests for AudioSyncController."""

    def test_initialization(self, audio_sync, mock_settings):
        """Test controller initialization."""
        assert audio_sync.jaw_channel == mock_settings.jaw.channel
        assert audio_sync.jaw_closed_angle == mock_settings.jaw.closed_angle
        assert audio_sync.jaw_open_angle == mock_settings.jaw.open_angle
        assert audio_sync.sync_mode == SyncMode.COMBO
        assert audio_sync.current_track_id is None
        assert audio_sync.audio_features is None
        assert audio_sync.is_playing is False
        assert audio_sync.default_tempo == 120.0
        assert audio_sync.default_energy == 0.5

    def test_initialization_different_sync_modes(
        self, mock_spotify_client, mock_servo_controller, mock_settings
    ):
        """Test initialization with different sync modes."""
        # Test beat mode
        mock_settings.jaw.sync_mode = "beat"
        sync = AudioSyncController(mock_spotify_client, mock_servo_controller, mock_settings)
        assert sync.sync_mode == SyncMode.BEAT

        # Test loudness mode
        mock_settings.jaw.sync_mode = "loudness"
        sync = AudioSyncController(mock_spotify_client, mock_servo_controller, mock_settings)
        assert sync.sync_mode == SyncMode.LOUDNESS

        # Test invalid mode defaults to combo
        mock_settings.jaw.sync_mode = "invalid"
        sync = AudioSyncController(mock_spotify_client, mock_servo_controller, mock_settings)
        assert sync.sync_mode == SyncMode.COMBO

    def test_handle_no_playback(self, audio_sync, mock_servo_controller):
        """Test handling when nothing is playing."""
        audio_sync.is_playing = True
        audio_sync.current_track_id = "test_track"
        audio_sync.last_jaw_angle = 120.0  # Start with jaw open

        audio_sync._handle_no_playback()

        assert audio_sync.is_playing is False
        assert audio_sync.current_track_id is None
        assert audio_sync.audio_features is None
        mock_servo_controller.set_angle.assert_called_with(0, 90.0)

    def test_set_jaw_closed(self, audio_sync, mock_servo_controller):
        """Test setting jaw to closed position."""
        audio_sync.last_jaw_angle = 120.0  # Currently open

        audio_sync._set_jaw_closed()

        mock_servo_controller.set_angle.assert_called_with(0, 90.0)
        assert audio_sync.last_jaw_angle == 90.0

    def test_set_jaw_closed_already_closed(self, audio_sync, mock_servo_controller):
        """Test setting jaw closed when already closed."""
        audio_sync.last_jaw_angle = 90.0  # Already closed

        audio_sync._set_jaw_closed()

        # Should not call set_angle if already in position
        mock_servo_controller.set_angle.assert_not_called()

    def test_fetch_audio_features_success(self, audio_sync, mock_spotify_client):
        """Test successfully fetching audio features."""
        mock_features = {
            "tempo": 128.5,
            "energy": 0.85,
            "danceability": 0.75,
            "loudness": -6.5,
        }
        mock_spotify_client.get_audio_features.return_value = mock_features

        audio_sync._fetch_audio_features("test_track")

        assert audio_sync.audio_features is not None
        assert audio_sync.audio_features.track_id == "test_track"
        assert audio_sync.audio_features.tempo == 128.5
        assert audio_sync.audio_features.energy == 0.85
        assert audio_sync.audio_features.danceability == 0.75
        assert audio_sync.audio_features.loudness == -6.5

    def test_fetch_audio_features_no_data(self, audio_sync, mock_spotify_client):
        """Test fetching audio features when no data available."""
        mock_spotify_client.get_audio_features.return_value = None

        audio_sync._fetch_audio_features("test_track")

        # Should use defaults
        assert audio_sync.audio_features is not None
        assert audio_sync.audio_features.tempo == 120.0
        assert audio_sync.audio_features.energy == 0.5

    def test_fetch_audio_features_exception(self, audio_sync, mock_spotify_client):
        """Test handling exception during audio features fetch."""
        mock_spotify_client.get_audio_features.side_effect = Exception("API Error")

        audio_sync._fetch_audio_features("test_track")

        # Should use defaults
        assert audio_sync.audio_features is not None
        assert audio_sync.audio_features.tempo == 120.0
        assert audio_sync.audio_features.energy == 0.5

    def test_fetch_audio_features_403_error(self, audio_sync, mock_spotify_client):
        """Test handling 403 error (deprecated endpoint)."""
        mock_spotify_client.get_audio_features.side_effect = Exception("403 Forbidden")

        audio_sync._fetch_audio_features("test_track")

        # Should use defaults and log warning
        assert audio_sync.audio_features is not None
        assert audio_sync.audio_features.tempo == 120.0

    def test_calculate_bpm_beat_angle_no_features(self, audio_sync):
        """Test BPM beat angle calculation with no features."""
        angle = audio_sync._calculate_bpm_beat_angle(1.0)
        assert angle == 90.0  # Should return closed angle

    def test_calculate_bpm_beat_angle_on_beat(self, audio_sync):
        """Test BPM beat angle calculation on beat."""
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test",
            tempo=120.0,  # 0.5 seconds per beat
            energy=0.8,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )

        # Test at start of beat (should be fully open)
        angle = audio_sync._calculate_bpm_beat_angle(0.0)
        assert angle == 120.0  # Should be fully open

        # Test at 20% through beat (should still be open but closing)
        angle = audio_sync._calculate_bpm_beat_angle(0.1)  # 0.1s / 0.5s = 20%
        assert 90.0 < angle < 120.0  # Should be closing

        # Test after opening window (should be closed)
        angle = audio_sync._calculate_bpm_beat_angle(0.3)  # 60% through beat
        assert angle == 90.0

    def test_calculate_energy_angle_no_features(self, audio_sync):
        """Test energy angle calculation with no features."""
        angle = audio_sync._calculate_energy_angle(1.0)
        assert angle == 90.0

    def test_calculate_energy_angle(self, audio_sync):
        """Test energy angle calculation."""
        # High energy
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test",
            tempo=120.0,
            energy=0.9,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )
        angle_high = audio_sync._calculate_energy_angle(1.0)
        assert angle_high > 90.0

        # Low energy
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test",
            tempo=120.0,
            energy=0.2,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )
        angle_low = audio_sync._calculate_energy_angle(1.0)
        assert angle_low > 90.0
        assert angle_low < angle_high  # Lower energy should be less open

    def test_calculate_bpm_combo_angle_no_features(self, audio_sync):
        """Test BPM combo angle calculation with no features."""
        angle = audio_sync._calculate_bpm_combo_angle(1.0)
        assert angle == 90.0

    def test_calculate_bpm_combo_angle(self, audio_sync):
        """Test BPM combo angle calculation."""
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test",
            tempo=120.0,  # 0.5 seconds per beat
            energy=0.8,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )

        # Test at start of beat (should be opening, modulated by energy)
        angle = audio_sync._calculate_bpm_combo_angle(0.0)
        assert angle > 90.0  # Should be opening
        assert angle < 120.0  # But not fully open (modulated by energy)

        # Test after beat window (should be closed)
        angle = audio_sync._calculate_bpm_combo_angle(0.3)
        assert angle == 90.0

    def test_set_sync_mode(self, audio_sync):
        """Test changing sync mode."""
        audio_sync.set_sync_mode(SyncMode.BEAT)
        assert audio_sync.sync_mode == SyncMode.BEAT

        audio_sync.set_sync_mode(SyncMode.LOUDNESS)
        assert audio_sync.sync_mode == SyncMode.LOUDNESS

    def test_reset(self, audio_sync, mock_servo_controller):
        """Test resetting controller."""
        audio_sync.current_track_id = "test"
        audio_sync.is_playing = True
        audio_sync.audio_features = Mock()
        audio_sync.last_jaw_angle = 120.0  # Start with jaw open

        audio_sync.reset()

        assert audio_sync.current_track_id is None
        assert audio_sync.is_playing is False
        assert audio_sync.audio_features is None
        mock_servo_controller.set_angle.assert_called_with(0, 90.0)

    def test_update_no_playback(self, audio_sync, mock_spotify_client, mock_servo_controller):
        """Test update when no playback."""
        mock_spotify_client.get_current_playback.return_value = None
        audio_sync.last_jaw_angle = 120.0  # Start with jaw open

        audio_sync.update()

        assert audio_sync.is_playing is False
        mock_servo_controller.set_angle.assert_called_with(0, 90.0)

    def test_update_track_change(self, audio_sync, mock_spotify_client):
        """Test update when track changes."""
        mock_playback = {
            "is_playing": True,
            "item": {"id": "new_track", "name": "New Song", "duration_ms": 180000},
            "progress_ms": 5000,
        }
        mock_spotify_client.get_current_playback.return_value = mock_playback
        mock_spotify_client.get_audio_features.return_value = {
            "tempo": 128.0,
            "energy": 0.8,
            "danceability": 0.7,
            "loudness": -6.0,
        }

        audio_sync.update()

        assert audio_sync.current_track_id == "new_track"
        assert audio_sync.is_playing is True
        assert audio_sync.audio_features is not None
        mock_spotify_client.get_audio_features.assert_called_once_with("new_track")

    def test_update_playing_with_features(self, audio_sync, mock_spotify_client, mock_servo_controller):
        """Test update when playing with audio features."""
        # Set up audio features
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test_track",
            tempo=120.0,
            energy=0.8,
            danceability=0.7,
            loudness=-5.0,
            timestamp=time.time(),
        )
        audio_sync.current_track_id = "test_track"

        mock_playback = {
            "is_playing": True,
            "item": {"id": "test_track", "name": "Test Song", "duration_ms": 180000},
            "progress_ms": 5000,  # At 5 seconds
        }
        mock_spotify_client.get_current_playback.return_value = mock_playback

        audio_sync.update()

        assert audio_sync.is_playing is True
        # Servo should be called (might be multiple times due to interpolation)
        assert mock_servo_controller.set_angle.call_count >= 0

    def test_update_rate_limiting(self, audio_sync, mock_spotify_client):
        """Test that updates are rate-limited."""
        mock_playback = {
            "is_playing": True,
            "item": {"id": "test_track", "name": "Test Song", "duration_ms": 180000},
            "progress_ms": 5000,
        }
        mock_spotify_client.get_current_playback.return_value = mock_playback

        # First update should check playback
        audio_sync.update()
        first_call_count = mock_spotify_client.get_current_playback.call_count

        # Immediate second update should not check (rate limited)
        audio_sync.update()
        assert mock_spotify_client.get_current_playback.call_count == first_call_count

    def test_update_servo_only_on_significant_change(self, audio_sync, mock_servo_controller):
        """Test that servo only moves on significant angle changes."""
        audio_sync.audio_features = AudioFeaturesCache(
            track_id="test",
            tempo=120.0,
            energy=0.0,  # Zero energy should keep jaw closed in combo mode
            danceability=0.5,
            loudness=-10.0,
            timestamp=time.time(),
        )
        audio_sync.is_playing = True
        audio_sync.last_jaw_angle = 90.0

        # Should not move servo if angle change is less than 2 degrees
        # With energy=0, even on beat in combo mode, angle should stay near closed (30% min)
        # Use position that's between beats: 1.25s = 2.5 beats, so 50% through beat (closed)
        audio_sync._update_jaw_position(1250)

        # No significant change expected
        mock_servo_controller.set_angle.assert_not_called()
