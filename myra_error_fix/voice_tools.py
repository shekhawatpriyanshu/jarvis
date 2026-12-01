import logging
import asyncio
import os
import wave
import time
import numpy as np
from typing import Annotated
from livekit import agents
import pyaudio

logger = logging.getLogger(__name__)

# Constants for Audio
CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100
RECORD_SECONDS = 5
OUTPUT_FILENAME = "voice_effect_output.wav"

@agents.function_tool
async def apply_voice_effect(
    effect_type: Annotated[str, "Type of effect: 'robot', 'helium', 'deep', 'echo'"],
    duration: Annotated[int, "Duration to record in seconds"] = 5
) -> str:
    """
    Records your voice, applies a fun audio effect, and plays it back.
    Useful for pranks or testing voice modulation.
    """
    try:
        # 1. Record Audio
        temp_filename = "temp_recording.wav"
        await asyncio.to_thread(_record_audio, temp_filename, duration)
        
        # 2. Process Audio
        output_filename = f"effect_{effect_type}.wav"
        success = await asyncio.to_thread(_process_audio, temp_filename, output_filename, effect_type)
        
        if not success:
            return "❌ Failed to apply audio effect."
            
        # 3. Playback
        await asyncio.to_thread(_play_audio, output_filename)
        
        return f"✅ Applied '{effect_type}' effect and played back."
        
    except Exception as e:
        return f"❌ Error in voice tools: {str(e)}"

def _record_audio(filename, duration):
    p = pyaudio.PyAudio()
    stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)
    
    logger.info("Recording started...")
    frames = []
    
    for _ in range(0, int(RATE / CHUNK * duration)):
        data = stream.read(CHUNK)
        frames.append(data)
        
    logger.info("Recording finished.")
    
    stream.stop_stream()
    stream.close()
    p.terminate()
    
    wf = wave.open(filename, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(p.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    wf.writeframes(b''.join(frames))
    wf.close()

def _play_audio(filename):
    wf = wave.open(filename, 'rb')
    p = pyaudio.PyAudio()
    
    stream = p.open(format=p.get_format_from_width(wf.getsampwidth()),
                    channels=wf.getnchannels(),
                    rate=wf.getframerate(),
                    output=True)
    
    data = wf.readframes(CHUNK)
    while len(data) > 0:
        stream.write(data)
        data = wf.readframes(CHUNK)
        
    stream.stop_stream()
    stream.close()
    p.terminate()

def _process_audio(input_file, output_file, effect):
    try:
        # Read raw data
        wf = wave.open(input_file, 'rb')
        params = wf.getparams()
        nframes = wf.getnframes()
        frames = wf.readframes(nframes)
        wf.close()
        
        # Convert to numpy array
        audio_data = np.frombuffer(frames, dtype=np.int16)
        
        # Apply Effects
        if effect == 'robot':
            # Robot: Modulation with sine wave (Tremolo/Ring Mod)
            t = np.arange(len(audio_data))
            # Modulate with 50Hz sine wave
            modulation = np.sin(2 * np.pi * 50 * t / RATE)
            processed_data = (audio_data * modulation).astype(np.int16)
            
        elif effect == 'helium':
            # Helium: Speed up playback (Pitch Shift Up) without preserving duration (Simple resampling)
            # Taking every 2nd sample effectively doubles speed/pitch
            indices = np.arange(0, len(audio_data), 1.5) # 1.5x speed
            indices = indices[indices < len(audio_data)].astype(int)
            processed_data = audio_data[indices]
            
        elif effect == 'deep':
            # Deep: Slow down (Pitch Shift Down)
            # Linear interpolation to stretch (Simple repetition for speed)
            processed_data = np.repeat(audio_data, 2) # 0.5x speed
            
        elif effect == 'echo':
            # Echo: Add delayed signal
            delay_samples = int(RATE * 0.3) # 300ms delay
            decay = 0.5
            
            echo_data = np.zeros(len(audio_data) + delay_samples, dtype=np.int16)
            echo_data[:len(audio_data)] += audio_data
            
            # Add echo
            delayed = (audio_data * decay).astype(np.int16)
            echo_data[delay_samples:] += delayed
            
            processed_data = echo_data
            
        else:
            processed_data = audio_data
            
        # Write output
        wf = wave.open(output_file, 'wb')
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(params.sampwidth)
        wf.setframerate(RATE)
        wf.writeframes(processed_data.tobytes())
        wf.close()
        return True
        
    except Exception as e:
        logger.error(f"Error processing audio: {e}")
        return False
