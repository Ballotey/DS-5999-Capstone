"""Step 1: check that Python packages, the API key and the videos folder are all working.

Run:  python src/check_setup.py
"""
from common import load_settings, list_videos, VIDEOS

key, model = load_settings()
print(f"API key found (ends in ...{key[-4:]}). Model set to: {model}")

from google import genai
client = genai.Client(api_key=key)

print("\nModels your key can use for this project:")
names = []
for m in client.models.list():
    if "generateContent" in (m.supported_actions or []) and "gemini" in m.name:
        names.append(m.name.replace("models/", ""))
for n in sorted(names):
    print("  ", n)
if model not in names:
    print(f"\nWARNING: '{model}' is not in the list above. Pick one with 'flash' in the name and put it in .env as GEMINI_MODEL.")

reply = client.models.generate_content(model=model, contents="Reply with the single word: ready")
print(f"\nTest call to {model}: {reply.text.strip()}")

videos = list_videos()
print(f"\n{len(videos)} video(s) in {VIDEOS}:")
for v in videos:
    print("  ", v.name)
if not videos:
    print("  (none yet: copy your practice videos into the videos folder)")
