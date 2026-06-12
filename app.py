import os
import wave
import threading
import pyaudiowpatch as pyaudio
import speech_recognition as sr
import pyttsx3
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# Audio hardware configurations
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 16000
CHUNK = 1024
WAVE_OUTPUT_FILENAME = "local_microphone_recording.wav"

is_recording = False
recording_thread = None


def record_microphone_pyaudio():
    """Captures continuous voice from the local hardware microphone configuration."""
    global is_recording
    p = pyaudio.PyAudio()

    stream = p.open(format=FORMAT,
                    channels=CHANNELS,
                    rate=RATE,
                    input=True,
                    frames_per_buffer=CHUNK)

    frames = []
    print("* Bi-lingual Speech Engine Listening...")

    while is_recording:
        data = stream.read(CHUNK)
        frames.append(data)

    stream.stop_stream()
    stream.close()
    p.terminate()

    wf = wave.open(WAVE_OUTPUT_FILENAME, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(p.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    wf.writeframes(b''.join(frames))
    wf.close()


def run_speech_to_speech_loop():
    """Processes captured speech and routes it directly to spoken audio output."""
    recognizer = sr.Recognizer()
    detected_text = ""
    is_malayalam = False

    if not os.path.exists(WAVE_OUTPUT_FILENAME):
        return "[Audio pipeline empty]"

    # 1. Dual-Language Speech-to-Text Recognition Step
    try:
        with sr.AudioFile(WAVE_OUTPUT_FILENAME) as source:
            audio_data = recognizer.record(source)

        # First checkpoint attempt: Try processing as native English
        try:
            detected_text = recognizer.recognize_google(audio_data, language='en-US')
            print(f"Engine Decoded (English): {detected_text}")
        except sr.UnknownValueError:
            # Second checkpoint attempt: If English fails, decode using Malayalam
            detected_text = recognizer.recognize_google(audio_data, language='ml-IN')
            is_malayalam = True
            print(f"Engine Decoded (Malayalam): {detected_text}")

    except sr.UnknownValueError:
        detected_text = "[Could not compute voice signatures]"
    except Exception as e:
        detected_text = f"[Engine Fault: {str(e)}]"
    finally:
        if os.path.exists(WAVE_OUTPUT_FILENAME):
            os.remove(WAVE_OUTPUT_FILENAME)

    # 2. Text-to-Speech Audio Loop Generation Step (Speech output)
    if detected_text and not detected_text.startswith("["):
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")

        selected_voice_id = None

        if is_malayalam:
            engine.setProperty("rate", 140)  # Slower rate for Malayalam syllables
            # Locate the Malayalam voice engine ID registered on your system
            for voice in voices:
                if "ml" in voice.languages or "malayalam" in voice.name.lower():
                    selected_voice_id = voice.id
                    break
        else:
            engine.setProperty("rate", 160)  # Standard speed for English
            # Target standard English voice profile
            for voice in voices:
                if "en" in voice.languages or "english" in voice.name.lower():
                    selected_voice_id = voice.id
                    break

        # Apply voice configuration profile if located on system
        if selected_voice_id:
            engine.setProperty("voice", selected_voice_id)

        # Force the computer speakers to immediately respond voice-to-voice
        engine.say(detected_text)
        engine.runAndWait()
        engine.stop()

    return detected_text


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/start", methods=["POST"])
def start_recording():
    global is_recording, recording_thread
    if not is_recording:
        is_recording = True
        recording_thread = threading.Thread(target=record_microphone_pyaudio)
        recording_thread.start()
        return jsonify({"status": "Listening system activated"})
    return jsonify({"status": "Already processing"}), 400


@app.route("/stop", methods=["POST"])
def stop_recording():
    global is_recording, recording_thread
    if is_recording:
        is_recording = False
        if recording_thread:
            recording_thread.join()

        # Fire the speech-to-speech engine conversion process loop
        final_transcript = run_speech_to_speech_loop()
        return jsonify({"status": "Completed", "transcript": final_transcript})
    return jsonify({"status": "Audio idle state"}), 400


if __name__ == "__main__":
    app.run(debug=True, port=5000, threaded=False)