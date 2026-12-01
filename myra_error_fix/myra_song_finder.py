"""
MYRA Song Recognition Module
Powered by ACRCloud Audio Fingerprinting API

This module handles real-time song identification by:
1. Recording ambient audio via microphone (6-8 seconds)
2. Sending fingerprint to ACRCloud API
3. Extracting and presenting song metadata
4. Offering additional music discovery features
"""

import os
import json
import time
import tempfile
import wave
from datetime import datetime
from typing import Dict, Optional, List
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

try:
    import pyaudio
except ImportError:
    pyaudio = None

try:
    from acrcloud import ACRcloud
except ImportError:
    try:
        import acrcloud
        ACRcloud = acrcloud.ACRcloud
    except (ImportError, AttributeError):
        ACRcloud = None


class ACRCloudSongFinder:
    """
    Song Recognition Engine using ACRCloud Audio Fingerprinting API
    Uses the official acrcloud-recognizer library for proper authentication
    """
    
    def __init__(self):
        """Initialize with API credentials from environment variables"""
        self.host = os.getenv('ACRCLOUD_HOST', '').strip()
        self.access_key = os.getenv('ACRCLOUD_ACCESS_KEY', '').strip()
        self.access_secret = os.getenv('ACRCLOUD_ACCESS_SECRET', '').strip()
        
        # Ensure host has https:// scheme
        if self.host and not self.host.startswith('https://'):
            self.host = f'https://{self.host}'
        
        # Debug: Print credentials (masked)
        print("Credentials loaded:")
        print(f"   Host: {self.host}")
        print(f"   Access Key: {self.access_key[:10]}..." if self.access_key else "   Access Key: MISSING")
        print(f"   Access Secret: {self.access_secret[:10]}..." if self.access_secret else "   Access Secret: MISSING")
        
        # Audio recording settings
        self.sample_rate = 44100
        self.chunk_size = 4096
        self.channels = 1
        
        # Recording duration: 6-8 seconds
        self.recording_duration_min = 6
        self.recording_duration_max = 8
        
        # Validation
        if not all([self.host, self.access_key, self.access_secret]):
            raise ValueError("Missing ACRCloud API credentials in environment variables")
        
        # Initialize ACRCloud recognizer with official library
        if not ACRcloud:
            raise ValueError("acrcloud library not installed. Install with: pip install acrcloud")
        
        try:
            config = {
                'host': self.host,
                'key': self.access_key,
                'secret': self.access_secret
            }
            self.recognizer = ACRcloud(config)
            print("ACRCloud recognizer initialized successfully")
        except Exception as e:
            raise ValueError(f"Failed to initialize ACRCloud recognizer: {str(e)}")
    
    def acknowledge_user(self) -> str:
        """Step 1: Acknowledge user politely and briefly"""
        message = "Listening to the song, please keep it playing for a few seconds..."
        print(message)
        return message
    
    def _get_audio_device(self, p):
        """Find the first available input device"""
        try:
            device_count = p.get_device_count()
            if device_count == 0:
                return None
            
            # Try to find the default input device
            for i in range(device_count):
                device_info = p.get_device_info_by_index(i)
                if device_info.get('maxInputChannels') > 0:
                    return i
            return None
        except Exception as e:
            print(f"Error querying audio devices: {str(e)}")
            return None
    
    def record_audio(self, duration: int = 7) -> Optional[bytes]:
        """
        Step 2: Record ambient audio via microphone
        
        Args:
            duration: Recording duration in seconds (default 7, range 6-8)
        
        Returns:
            Audio data in bytes, or None if recording fails
        """
        if not pyaudio:
            print("PyAudio not installed. Cannot record audio.")
            print("   Install with: pip install pyaudio")
            return None
        
        if duration < self.recording_duration_min or duration > self.recording_duration_max:
            duration = 7
        
        try:
            p = pyaudio.PyAudio()
            
            # Get available audio device
            device_index = self._get_audio_device(p)
            
            if device_index is None:
                print("No audio input device found on this system.")
                print("   Please check:")
                print("   * Microphone is connected and enabled")
                print("   * Audio drivers are installed")
                print("   * Device is not in use by another application")
                p.terminate()
                return None
            
            # Get device info for logging
            device_info = p.get_device_info_by_index(device_index)
            device_name = device_info.get('name', 'Unknown Device')
            print(f"Using device: {device_name}")
            
            # Open microphone stream with explicit device index
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=min(self.channels, int(device_info.get('maxInputChannels', 1))),
                rate=int(device_info.get('defaultSampleRate', self.sample_rate)),
                input=True,
                input_device_index=device_index,
                frames_per_buffer=self.chunk_size
            )
            
            if not stream.is_active():
                stream.start_stream()
            
            print(f"Recording... ({duration} seconds)")
            frames = []
            
            # Record audio frames
            for _ in range(0, int(self.sample_rate / self.chunk_size * duration)):
                try:
                    data = stream.read(self.chunk_size)
                    if data:
                        frames.append(data)
                except IOError as io_err:
                    print(f"Audio frame read warning: {io_err}")
                    continue
            
            # Stop recording
            stream.stop_stream()
            stream.close()
            p.terminate()
            
            if not frames:
                print("No audio data recorded. Please check microphone.")
                return None
            
            # Convert raw frames to bytes
            audio_data = b''.join(frames)
            
            # Create proper WAV format with headers for ACRCloud
            wav_data = self._create_wav_data(audio_data)
            
            print("Recording complete. Analyzing...")
            return wav_data
            
        except Exception as e:
            print(f"Recording error: {str(e)}")
            print(f"   Error type: {type(e).__name__}")
            return None
    
    def _create_wav_data(self, pcm_data: bytes) -> bytes:
        """
        Create proper WAV file format from raw PCM audio data
        ACRCloud requires properly formatted WAV files with headers
        
        Args:
            pcm_data: Raw PCM audio bytes
        
        Returns:
            Complete WAV file format with headers
        """
        try:
            # Create temporary WAV file
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                wav_path = tmp.name
            
            # Write WAV file with proper headers
            with wave.open(wav_path, 'wb') as wav_file:
                wav_file.setnchannels(self.channels)
                wav_file.setsampwidth(4)  # float32 = 4 bytes
                wav_file.setframerate(self.sample_rate)
                wav_file.writeframes(pcm_data)
            
            # Read back the complete WAV file
            with open(wav_path, 'rb') as f:
                wav_bytes = f.read()
            
            # Clean up temp file
            try:
                os.remove(wav_path)
            except:
                pass
            
            return wav_bytes
        except Exception as e:
            print(f"WAV creation error: {str(e)}")
            return pcm_data
            
        except Exception as e:
            print(f"Recording error: {str(e)}")
            print(f"   Error type: {type(e).__name__}")
            return None
    
    def identify_song(self, audio_data: bytes) -> Optional[Dict]:
        """
        Step 3: Send audio to ACRCloud API for identification
        Uses the official ACRCloud library which handles authentication
        
        Args:
            audio_data: Raw audio bytes from microphone
        
        Returns:
            API response with song metadata, or None if identification fails
        """
        if not audio_data or len(audio_data) == 0:
            print("No audio data to send")
            return None
        
        temp_audio_file = None
        try:
            print(f"Sending audio to ACRCloud API...")
            print(f"   Audio size: {len(audio_data)} bytes")
            
            # Save audio to temporary file (library expects a file path)
            with tempfile.NamedTemporaryFile(suffix='.wav', delete=False) as tmp:
                tmp.write(audio_data)
                temp_audio_file = tmp.name
            
            print(f"   Temp file: {temp_audio_file}")
            
            # Use official library to recognize - pass the file path
            result = self.recognizer.recognizer(temp_audio_file)
            
            print(f"API Response received")
            
            if isinstance(result, str):
                result = json.loads(result)
            
            print(f"Result: {json.dumps(result, indent=2)[:500]}")
            
            return result
            
        except Exception as e:
            print(f"API error: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
        finally:
            # Clean up temp file
            if temp_audio_file and os.path.exists(temp_audio_file):
                try:
                    os.remove(temp_audio_file)
                except:
                    pass
    
    def extract_song_info(self, api_response: Dict) -> Optional[Dict]:
        """
        Extract song metadata from API response
        
        Args:
            api_response: Response from ACRCloud API
        
        Returns:
            Formatted song information dict
        """
        try:
            # ACRCloud response structure: { "status": { "code": X, "msg": "..." }, "metadata": { ... } }
            status = api_response.get('status', {})
            response_code = status.get('code', -1)
            status_msg = status.get('msg', 'Unknown error')
            
            print(f"API Status Code: {response_code} - {status_msg}")
            
            # Code 0 means success
            if response_code != 0:
                print(f"API returned code {response_code}: {status_msg}")
                return None
            
            # Get metadata and music results
            metadata = api_response.get('metadata', {})
            music_results = metadata.get('music', [])
            
            if not music_results or len(music_results) == 0:
                print("No music matches found in API response")
                return None
            
            # Get the best match (first result, highest confidence)
            song = music_results[0]
            
            # Extract artist info
            artists = song.get('artists', [])
            artist_name = 'Unknown'
            if artists and len(artists) > 0:
                artist_name = artists[0].get('name', 'Unknown')
            
            # Extract album info
            album_info = song.get('album', {})
            album_name = album_info.get('name', None) if album_info else None
            
            # Extract release date
            release_date = song.get('release_date', '')
            release_year = None
            if release_date:
                release_year = release_date.split('-')[0] if '-' in release_date else release_date[:4]
            
            # Extract genres
            genres = []
            genre_list = song.get('genres', [])
            if genre_list:
                genres = [g.get('name', '') for g in genre_list if g.get('name')]
            
            # Get confidence score from result
            result_info = api_response.get('result', {})
            confidence = result_info.get('confidence', 0)
            
            song_info = {
                'title': song.get('title', 'Unknown'),
                'artist': artist_name,
                'album': album_name,
                'release_year': release_year,
                'genres': genres,
                'duration': song.get('duration_ms', None),
                'score': confidence,
                'external_metadata': song.get('external_metadata', {})
            }
            
            print(f"Song matched! Confidence: {confidence}%")
            return song_info
            
        except (KeyError, IndexError, TypeError) as e:
            print(f"Error parsing API response: {str(e)}")
            import traceback
            traceback.print_exc()
            return None
    
    def format_response(self, song_info: Dict) -> str:
        """
        Step 4: Format and present song information in friendly tone
        
        Args:
            song_info: Extracted song metadata
        
        Returns:
            Formatted response string
        """
        title = song_info.get('title', 'Unknown')
        artist = song_info.get('artist', 'Unknown')
        album = song_info.get('album')
        year = song_info.get('release_year')
        genres = song_info.get('genres', [])
        
        response = f"This song is **{title}** by **{artist}**.\n"
        
        if album:
            response += f"Album: {album}\n"
        
        if year:
            response += f"Released: {year}\n"
        
        if genres:
            genre_str = ", ".join(genres[:3])  # Show top 3 genres
            response += f"Genre: {genre_str}\n"
        
        confidence = song_info.get('score', 0)
        if confidence > 0:
            response += f"Confidence: {confidence}%\n"
        
        return response.strip()
    
    def offer_additional_help(self) -> List[str]:
        """
        Step 5: Offer additional music discovery features
        
        Returns:
            List of available options
        """
        options = [
            "Song meaning and background",
            "Mood analysis",
            "Similar song recommendations",
            "Links to streaming platforms"
        ]
        
        help_text = "\nWhat would you like to know?\n"
        for option in options:
            help_text += f"* {option}\n"
        
        print(help_text)
        return options
    
    def handle_identification_failure(self) -> str:
        """
        Step 6: Handle unsuccessful identification gracefully
        
        Returns:
            Failure message with suggestions
        """
        message = (
            "I couldn't identify this song clearly.\n"
            "Possible reasons:\n"
            "* Low volume - please play it a bit louder\n"
            "* Background noise - try a quieter environment\n"
            "* Song not in database - very rare songs may not be recognized\n\n"
            "Would you like to try again?"
        )
        print(message)
        return message
    
    def recognize_song(self) -> Optional[Dict]:
        """
        Main flow: Execute complete song recognition pipeline
        
        Returns:
            Complete song recognition result or None
        """
        try:
            # Step 1: Acknowledge user
            self.acknowledge_user()
            time.sleep(1)
            
            # Step 2: Record audio
            audio_data = self.record_audio(duration=7)
            if not audio_data:
                return None
            
            # Step 3: Send to API
            api_response = self.identify_song(audio_data)
            if not api_response:
                self.handle_identification_failure()
                return None
            
            # Step 4: Extract metadata
            song_info = self.extract_song_info(api_response)
            if not song_info:
                self.handle_identification_failure()
                return None
            
            # Step 4: Present song info
            response = self.format_response(song_info)
            print(response)
            
            # Step 5: Offer additional help
            self.offer_additional_help()
            
            return song_info
            
        except Exception as e:
            print(f"Unexpected error: {str(e)}")
            return None


class MYRAIntegration:
    """
    Integration layer for MYRA AI Assistant
    Provides interface to song recognition functionality
    """
    
    def __init__(self):
        """Initialize song finder"""
        try:
            self.song_finder = ACRCloudSongFinder()
            self.recognition_enabled = True
        except ValueError as e:
            print(f"Song recognition disabled: {e}")
            self.recognition_enabled = False
    
    def identify_playing_song(self) -> Optional[Dict]:
        """
        Public interface for MYRA to identify songs
        
        Triggers when user says:
        - "MYRA is song ko find karo"
        - "MYRA ye gaana kaunsa hai"
        - "Which song is this?"
        - "Identify this song"
        - "MYRA song batao"
        """
        if not self.recognition_enabled:
            return None
        
        return self.song_finder.recognize_song()
    
    def get_song_details(self, song_info: Dict, detail_type: str) -> str:
        """Get additional song details"""
        if detail_type.lower() in ['meaning', 'background', 'story']:
            return f"Background info for '{song_info.get('title')}' by {song_info.get('artist')} would be loaded from knowledge base..."
        elif detail_type.lower() in ['mood', 'vibe', 'feeling']:
            genres = song_info.get('genres', [])
            return f"Mood analysis based on genres: {', '.join(genres[:2])}"
        elif detail_type.lower() in ['similar', 'recommendations', 'alike']:
            return f"Similar to '{song_info.get('artist')}' - recommendations would load from music database..."
        else:
            return "I'm not sure what you're asking. Please ask about meaning, mood, or recommendations."


# Standalone testing
if __name__ == "__main__":
    print("=" * 60)
    print("MYRA Song Recognition Module - Test Mode")
    print("=" * 60)
    
    myra = MYRAIntegration()
    
    if myra.recognition_enabled:
        song = myra.identify_playing_song()
        if song:
            print("\nSong identification successful!")
            print(json.dumps(song, indent=2))
    else:
        print("Song recognition module not initialized")
        print("Please set environment variables:")
        print("- ACRCLOUD_HOST")
        print("- ACRCLOUD_ACCESS_KEY")
        print("- ACRCLOUD_ACCESS_SECRET")
