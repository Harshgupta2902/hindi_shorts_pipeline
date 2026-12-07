#!/usr/bin/env python3
"""Upload a rendered Short to YouTube as PRIVATE (the API's version of a draft), with all metadata.
Usage:  python upload.py stories/story1.json                       (private upload)
        python upload.py stories/story1.json --publish-at 2025-01-01T13:00:00+05:30   (scheduled)
        python upload.py --login                                   (one-time browser login only)
Reads: out/<name>.mp4, thumbnails/<name>_landscape.png, and the "meta" block of the story JSON.
Writes: out/<name>_uploaded.json (video id; a second run refuses to re-upload unless --force).
"""
import argparse, json, sys
from datetime import datetime
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

HERE = Path(__file__).parent
SECRETS = HERE / "client_secret.json"   # downloaded from Google Cloud Console (never commit)
TOKEN = HERE / "token.json"             # created after first login (never commit)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl"]

def get_service():
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES) if TOKEN.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    elif not creds or not creds.valid:
        if not SECRETS.exists():
            sys.exit(f"Missing {SECRETS.name}. See README section 'Auto upload' to create it.")
        creds = InstalledAppFlow.from_client_secrets_file(str(SECRETS), SCOPES).run_local_server(port=0)
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds)

def build_body(meta, publish_at):
    title = meta["title"].strip()
    if len(title) > 100: sys.exit(f"Title is {len(title)} chars, YouTube max is 100.")
    desc = meta.get("description", "").strip()
    tags_line = meta.get("hashtags", "").strip()
    if tags_line: desc += "\n\n" + tags_line
    if "#shorts" not in desc.lower(): desc += " #Shorts"
    tags, total = [], 0
    for t in (x.strip() for x in meta.get("tags", "").split(",")):
        if t and total + len(t) + 1 <= 480: tags.append(t); total += len(t) + 1   # API limit ~500 chars
    status = {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if publish_at:
        datetime.fromisoformat(publish_at)  # validates format
        status["publishAt"] = publish_at
    return {"snippet": {"title": title, "description": desc, "tags": tags, "categoryId": "24",
                        "defaultLanguage": "hi", "defaultAudioLanguage": "hi"}, "status": status}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story", nargs="?"); ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--publish-at", help="ISO time with offset, e.g. 2025-01-01T13:00:00+05:30 (stays private until then)")
    ap.add_argument("--playlist", help="playlist ID to add the video to")
    ap.add_argument("--force", action="store_true"); ap.add_argument("--login", action="store_true")
    a = ap.parse_args()
    yt = get_service()
    if a.login: print("Login OK, token saved."); return
    if not a.story: ap.error("story JSON required")
    name = Path(a.story).stem; out = Path(a.out)
    video, record = out / f"{name}.mp4", out / f"{name}_uploaded.json"
    if not video.exists(): sys.exit(f"Render first: {video} not found.")
    if record.exists() and not a.force: sys.exit(f"Already uploaded ({record.name}). Use --force to upload again.")
    meta = json.loads(Path(a.story).read_text(encoding="utf-8"))["meta"]
    body = build_body(meta, a.publish_at)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video), chunksize=8*1024*1024, resumable=True))
    resp = None
    while resp is None:
        st, resp = req.next_chunk()
        if st: print(f"uploading {int(st.progress()*100)}%")
    vid = resp["id"]; print("uploaded:", f"https://studio.youtube.com/video/{vid}/edit")
    result = {"video_id": vid, "privacy": body["status"]["privacyStatus"], "publishAt": a.publish_at}
    thumb = HERE / "thumbnails" / f"{name}_landscape.png"
    if thumb.exists():
        try: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb))).execute(); result["thumbnail"] = True
        except HttpError as e: print("thumbnail skipped (channel must be phone-verified):", e.reason if hasattr(e, "reason") else e)
    if a.playlist:
        yt.playlistItems().insert(part="snippet", body={"snippet": {"playlistId": a.playlist, "resourceId": {"kind": "youtube#video", "videoId": vid}}}).execute()
    pc = meta.get("pinned_comment")
    if pc:
        try:
            yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": pc}}}}).execute()
            result["comment_posted"] = True   # API cannot pin; pin it manually in Studio
        except HttpError as e: print("comment skipped (video may need to be public first):", e)
    record.write_text(json.dumps(result, indent=2), encoding="utf-8"); print(result)
if __name__ == "__main__": main()
