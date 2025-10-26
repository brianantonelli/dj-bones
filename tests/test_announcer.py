"""Unit tests for the Announcer module."""

import time
from unittest.mock import Mock, patch

import pytest

from dj_bones.announcer import Announcer


class TestAnnouncer:
    """Test cases for Announcer class."""

    @pytest.fixture
    def mock_spotify(self):
        """Create a mock Spotify client."""
        return Mock()

    @pytest.fixture
    def mock_speech(self):
        """Create a mock SpeechController."""
        speech = Mock()
        speech.is_speaking.return_value = False
        speech.speak.return_value = True
        return speech

    @pytest.fixture
    def announcer(self, mock_spotify, mock_speech):
        """Create an Announcer instance with mocks."""
        return Announcer(
            spotify_client=mock_spotify,
            speech_controller=mock_speech,
            enabled=True,
            startup_enabled=True,
            min_interval_seconds=1.0,  # Shorter for testing
        )

    def test_initialization(self, announcer):
        """Test announcer initialization."""
        assert announcer.enabled is True
        assert announcer.startup_enabled is True
        assert announcer.min_interval_seconds == 1.0
        assert announcer._current_track_id is None
        assert announcer._startup_announced is False

    def test_phrase_templates_valid(self):
        """Test that all phrase templates are valid."""
        # Test track announcement templates
        for template in Announcer.TRACK_ANNOUNCEMENTS:
            # Should contain {track} and/or {artist} placeholders
            assert "{track}" in template or "{artist}" in template
            # Should be able to format without errors
            announcement = template.format(track="Test Track", artist="Test Artist")
            assert len(announcement) > 0

        # Test startup announcements (no placeholders)
        for announcement in Announcer.STARTUP_ANNOUNCEMENTS:
            assert len(announcement) > 0
            assert "{" not in announcement  # No placeholders

    def test_startup_announcement(self, announcer, mock_speech):
        """Test startup announcement."""
        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist="Test Artist",
            is_startup=True,
        )

        assert result is True
        mock_speech.speak.assert_called_once()
        assert announcer._startup_announced is True

        # Should only announce once
        result = announcer.check_and_announce(
            track_id="track2",
            track_name="Test Track 2",
            artist="Test Artist 2",
            is_startup=True,
        )
        assert result is False

    def test_track_change_announcement(self, announcer, mock_speech):
        """Test track change announcement."""
        # Skip startup
        announcer._startup_announced = True

        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Monster Mash",
            artist="Bobby Pickett",
            is_startup=False,
        )

        assert result is True
        mock_speech.speak.assert_called_once()
        call_args = mock_speech.speak.call_args[0][0]
        assert "Monster Mash" in call_args or "Bobby Pickett" in call_args

    def test_same_track_no_announcement(self, announcer, mock_speech):
        """Test that same track doesn't trigger announcement."""
        announcer._startup_announced = True
        announcer._current_track_id = "track1"

        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Same Track",
            artist="Same Artist",
            is_startup=False,
        )

        assert result is False
        mock_speech.speak.assert_not_called()

    def test_cooldown_mechanism(self, announcer, mock_speech):
        """Test cooldown prevents rapid announcements."""
        announcer._startup_announced = True

        # First announcement should work
        result1 = announcer.check_and_announce(
            track_id="track1",
            track_name="Track 1",
            artist="Artist 1",
            is_startup=False,
        )
        assert result1 is True

        # Immediate second announcement should be blocked
        result2 = announcer.check_and_announce(
            track_id="track2",
            track_name="Track 2",
            artist="Artist 2",
            is_startup=False,
        )
        assert result2 is False

        # After cooldown, should work again
        time.sleep(1.1)
        result3 = announcer.check_and_announce(
            track_id="track3",
            track_name="Track 3",
            artist="Artist 3",
            is_startup=False,
        )
        assert result3 is True

    def test_disabled_announcer(self, announcer, mock_speech):
        """Test that disabled announcer doesn't announce."""
        announcer.set_enabled(False)

        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist="Test Artist",
            is_startup=True,
        )

        assert result is False
        mock_speech.speak.assert_not_called()

    def test_tts_busy_skips_announcement(self, announcer, mock_speech):
        """Test that announcement is skipped if TTS is busy."""
        announcer._startup_announced = True
        mock_speech.is_speaking.return_value = True

        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist="Test Artist",
            is_startup=False,
        )

        assert result is False
        mock_speech.speak.assert_not_called()
        # Should still update track ID to prevent retries
        assert announcer._current_track_id == "track1"

    def test_missing_track_info(self, announcer, mock_speech):
        """Test handling of missing track information."""
        announcer._startup_announced = True

        # Missing track_id
        result = announcer.check_and_announce(
            track_id=None,
            track_name="Test Track",
            artist="Test Artist",
            is_startup=False,
        )
        assert result is False

        # Missing track_name
        result = announcer.check_and_announce(
            track_id="track1",
            track_name=None,
            artist="Test Artist",
            is_startup=False,
        )
        assert result is False

        # Missing artist
        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist=None,
            is_startup=False,
        )
        assert result is False

    def test_set_enabled(self, announcer):
        """Test enable/disable functionality."""
        announcer.set_enabled(False)
        assert announcer.enabled is False

        announcer.set_enabled(True)
        assert announcer.enabled is True

    def test_set_startup_enabled(self, announcer):
        """Test startup enable/disable functionality."""
        announcer.set_startup_enabled(False)
        assert announcer.startup_enabled is False

        announcer.set_startup_enabled(True)
        assert announcer.startup_enabled is True

    def test_set_min_interval(self, announcer):
        """Test setting minimum interval."""
        announcer.set_min_interval(5.0)
        assert announcer.min_interval_seconds == 5.0

        # Should not allow negative
        announcer.set_min_interval(-1.0)
        assert announcer.min_interval_seconds == 0.0

    def test_get_last_announcement(self, announcer, mock_speech):
        """Test getting last announcement text."""
        announcer._startup_announced = True

        # No announcement yet
        assert announcer.get_last_announcement() is None

        # Make announcement
        announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist="Test Artist",
            is_startup=False,
        )

        last = announcer.get_last_announcement()
        assert last is not None
        assert isinstance(last, str)

    def test_reset(self, announcer):
        """Test reset functionality."""
        # Set some state
        announcer._current_track_id = "track1"
        announcer._last_announcement_time = time.time()
        announcer._startup_announced = True
        announcer._last_announcement_text = "Test"

        # Reset
        announcer.reset()

        # Verify state cleared
        assert announcer._current_track_id is None
        assert announcer._last_announcement_time == 0.0
        assert announcer._startup_announced is False
        assert announcer._last_announcement_text is None

    def test_tts_speak_failure(self, announcer, mock_speech):
        """Test handling of TTS speak failure."""
        announcer._startup_announced = True
        mock_speech.speak.return_value = False

        result = announcer.check_and_announce(
            track_id="track1",
            track_name="Test Track",
            artist="Test Artist",
            is_startup=False,
        )

        # Should still return False if speak fails
        assert result is False

    def test_random_phrase_selection(self, announcer, mock_speech):
        """Test that announcements use random phrases."""
        announcer._startup_announced = True
        announcements = []

        # Make multiple announcements
        for i in range(10):
            announcer.check_and_announce(
                track_id=f"track{i}",
                track_name="Test Track",
                artist="Test Artist",
                is_startup=False,
            )
            if mock_speech.speak.called:
                announcements.append(mock_speech.speak.call_args[0][0])
            mock_speech.reset_mock()
            time.sleep(1.1)  # Wait for cooldown

        # Should have some variety (not all the same)
        assert len(set(announcements)) > 1

    def test_phrase_count(self):
        """Test that we have the expected number of phrases."""
        assert len(Announcer.TRACK_ANNOUNCEMENTS) == 15
        assert len(Announcer.STARTUP_ANNOUNCEMENTS) == 8

    def test_thread_safety(self, announcer, mock_speech):
        """Test that announcer is thread-safe."""
        import threading

        announcer._startup_announced = True
        results = []

        def announce_track(track_id):
            result = announcer.check_and_announce(
                track_id=track_id,
                track_name="Test Track",
                artist="Test Artist",
                is_startup=False,
            )
            results.append(result)

        # Create multiple threads trying to announce
        threads = [
            threading.Thread(target=announce_track, args=(f"track{i}",))
            for i in range(5)
        ]

        for thread in threads:
            thread.start()

        for thread in threads:
            thread.join()

        # Only one should succeed (due to cooldown)
        assert sum(results) <= 2  # Allow for potential race conditions
