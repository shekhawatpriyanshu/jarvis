"""
voice_identity.py — Voice identity verification stub
If you have a real voice profile, implement full logic here.
Currently allows all users (reference_embedding = None).
"""

class VoiceIdentity:
    def __init__(self):
        # Set to None = no profile enrolled = all users allowed
        self.reference_embedding = None

    def enroll(self, audio_data: bytes):
        """Enroll a new voice profile from audio bytes."""
        print("[VoiceIdentity] Enrollment not implemented — all users allowed.")

    def verify(self, audio_data: bytes) -> float:
        """Returns similarity score 0.0–1.0. 1.0 = perfect match."""
        return 1.0
