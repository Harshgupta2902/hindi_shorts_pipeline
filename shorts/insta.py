#!/usr/bin/env python3
"""Upload rendered Reels to Instagram from story JSON files.
Usage:  python insta.py stories/story1.json [more.json ...]
        python insta.py --login                              (login & save session; auto-falls back to browser login if blocked)
        python insta.py --browser-login                      (login via Chrome/Edge browser window & save session)
        python insta.py --sessionid "<cookie>"               (save session from browser sessionid cookie)
        python insta.py stories/story1.json --dry-run        (preview caption & paths without uploading)
        python insta.py stories/story1.json --force          (re-upload even if already recorded)
Reads:  out/<name>.mp4, thumbnails/<name>_portrait.png, and the "meta" block of the story JSON.
Writes: out/<name>_insta_uploaded.json (media id & URL; a second run skips/refuses unless --force).
Auth:   Uses cached insta_session.json, or IG_USERNAME / IG_PASSWORD / IG_SESSIONID (env / .env / insta_credentials.json).
"""
import argparse
import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from PIL import Image

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

from instagrapi import Client
from instagrapi.exceptions import (
    BadCredentials,
    ChallengeRequired,
    ClientError,
    ClientNeedsUpgradeError,
    LoginRequired,
    TwoFactorRequired,
)

HERE = Path(__file__).parent
CREDS_FILE = HERE / "insta_credentials.json"  # optional local credentials (never commit)
SESSION_FILE = HERE / "insta_session.json"    # cached session settings (never commit)
MAX_CAPTION_LEN = 2200


def load_env():
    if load_dotenv:
        load_dotenv(HERE / ".env")
        load_dotenv(HERE.parent / ".env")


def resolve_story(arg: str) -> Path:
    p = Path(arg)
    if p.exists():
        return p
    for cand in (HERE / arg, HERE / "stories" / arg, HERE / "stories" / f"{arg}.json"):
        if cand.exists():
            return cand
    sys.exit(f"Story file not found: {arg}")


def read_credentials() -> dict:
    creds = {}
    if CREDS_FILE.exists():
        creds = json.loads(CREDS_FILE.read_text(encoding="utf-8"))
    return {
        "username": os.getenv("IG_USERNAME") or creds.get("username") or "",
        "password": os.getenv("IG_PASSWORD") or creds.get("password") or "",
        "sessionid": os.getenv("IG_SESSIONID") or creds.get("sessionid") or "",
    }


def save_credentials(username: str, password: str):
    CREDS_FILE.write_text(
        json.dumps({"username": username, "password": password}, indent=2) + "\n",
        encoding="utf-8",
    )


def _login_with_sessionid(cl: Client, raw_sessionid: str) -> Client:
    sid = unquote(raw_sessionid.strip().strip('"').strip("'"))
    if not sid:
        sys.exit("Empty Instagram sessionid.")
    cl.login_by_sessionid(sid)
    cl.dump_settings(SESSION_FILE)
    return cl


def _browser_login_sessionid(timeout_sec: int = 300) -> str:
    try:
        from selenium import webdriver
    except ImportError:
        sys.exit(
            "Selenium is not installed. Either `pip install selenium` or paste your browser "
            "`sessionid` cookie via `python insta.py --sessionid \"<cookie>\"`."
        )

    driver = None
    for browser_name, factory in (
        ("Chrome", lambda: webdriver.Chrome()),
        ("Edge", lambda: webdriver.Edge()),
    ):
        try:
            driver = factory()
            print(f"Opened {browser_name} for Instagram login.")
            break
        except Exception:
            driver = None
    if driver is None:
        sys.exit(
            "Could not launch Chrome or Edge via Selenium. "
            "Copy the `sessionid` cookie from instagram.com in your browser and run:\n"
            "  python insta.py --sessionid \"<your_sessionid>\""
        )

    try:
        driver.get("https://www.instagram.com/accounts/login/")
        print("Log in to Instagram in the browser window (including any 2FA/verification). Waiting up to 5 minutes...")
        deadline = time.time() + timeout_sec
        blocked_paths = ("/accounts/login", "/two_factor", "/challenge", "/checkpoint")
        while time.time() < deadline:
            try:
                cur_url = driver.current_url or ""
                sess = driver.get_cookie("sessionid")
                uid = driver.get_cookie("ds_user_id")
            except Exception:
                break
            if sess and uid and sess.get("value") and not any(p in cur_url for p in blocked_paths):
                return sess["value"]
            time.sleep(1.0)
        sys.exit("Timed out waiting for Instagram browser login.")
    finally:
        try:
            driver.quit()
        except Exception:
            pass


def get_client(
    force_login: bool = False,
    code: str = "",
    sessionid: str = "",
    browser_login: bool = False,
) -> Client:
    load_env()
    cl = Client()
    cl.delay_range = [1, 3]

    if browser_login:
        sid = _browser_login_sessionid()
        return _login_with_sessionid(cl, sid)

    if sessionid:
        return _login_with_sessionid(cl, sessionid)

    if SESSION_FILE.exists() and not force_login:
        try:
            cl.load_settings(SESSION_FILE)
        except Exception as e:
            print(f"Warning: could not load {SESSION_FILE.name}: {e}")

        if cl.user_id:
            try:
                cl.account_info()
                cl.dump_settings(SESSION_FILE)
                return cl
            except LoginRequired:
                print("Saved Instagram session expired; logging in again...")
            except ClientError as e:
                if "bloks_versioning_id" in str(e):
                    cl.load_settings(SESSION_FILE, override_app_version=True)
                else:
                    print(f"Session check failed ({e}); logging in again...")

    creds = read_credentials()
    sid = creds["sessionid"]
    username = creds["username"].strip()
    password = creds["password"]
    two_fa = (code or os.getenv("IG_2FA_CODE") or "").strip()

    if sid and not (force_login and username and password):
        return _login_with_sessionid(cl, sid)

    if not username or not password:
        if not sys.stdin.isatty():
            sys.exit(
                f"Missing Instagram credentials. Run `python {Path(__file__).name} --login` "
                "or set IG_USERNAME and IG_PASSWORD (env / .env / insta_credentials.json)."
            )
        if not username:
            username = input("Instagram username: ").strip()
        if not password:
            password = getpass.getpass("Instagram password: ")
        if not username or not password:
            sys.exit("Username and password are required.")
        save_ans = input(f"Save credentials to {CREDS_FILE.name} for auto.sh? [y/N]: ").strip().lower()
        if save_ans in ("y", "yes"):
            save_credentials(username, password)

    try:
        cl.login(username, password, relogin=force_login and SESSION_FILE.exists(), verification_code=two_fa)
    except TwoFactorRequired as e:
        if two_fa or not sys.stdin.isatty():
            sys.exit(f"2FA required: {e}. Pass --code <code> or set IG_2FA_CODE.")
        two_fa = input("Enter Instagram 2FA code: ").strip()
        cl.login(username, password, verification_code=two_fa)
    except (ClientNeedsUpgradeError, ChallengeRequired, ClientError) as e:
        print(f"Direct app login was rejected by Instagram ({type(e).__name__}: {e}).")
        if not sys.stdin.isatty():
            sys.exit(
                "Run `python insta.py --browser-login` (or `--sessionid \"<cookie>\"`) to save a valid session."
            )
        ans = input("Open Chrome/Edge to log in via Instagram web and save session? [Y/n]: ").strip().lower()
        if ans in ("", "y", "yes"):
            sid = _browser_login_sessionid()
            return _login_with_sessionid(cl, sid)
        manual_sid = input("Or paste Instagram `sessionid` cookie from browser (Enter to cancel): ").strip()
        if manual_sid:
            return _login_with_sessionid(cl, manual_sid)
        sys.exit(1)
    except BadCredentials as e:
        sys.exit(f"Instagram login failed: {e}")

    cl.dump_settings(SESSION_FILE)
    return cl


def build_hashtags(raw_tags: str) -> str:
    tokens = []
    seen = set()
    for tag in raw_tags.split():
        if not tag.startswith("#"):
            tag = "#" + tag
        low = tag.lower()
        if low == "#shorts":
            for ig_tag in ("#Reels", "#HindiReels"):
                if ig_tag.lower() not in seen:
                    seen.add(ig_tag.lower())
                    tokens.append(ig_tag)
            continue
        if low not in seen:
            seen.add(low)
            tokens.append(tag)
    for extra in ("#Reels", "#KahaniKothi"):
        if extra.lower() not in seen:
            seen.add(extra.lower())
            tokens.append(extra)
    return " ".join(tokens[:28])


def build_caption(meta: dict) -> str:
    title = meta.get("title", "").strip()
    desc = meta.get("description", "").strip()
    tags_line = build_hashtags(meta.get("hashtags", "").strip())

    parts = [p for p in (title, desc) if p]
    body = "\n\n".join(parts)
    if tags_line:
        full = f"{body}\n\n{tags_line}" if body else tags_line
    else:
        full = body

    if len(full) <= MAX_CAPTION_LEN:
        return full

    suffix = f"\n\n{tags_line}" if tags_line else ""
    budget = MAX_CAPTION_LEN - len(suffix)
    if budget <= 0:
        return full[:MAX_CAPTION_LEN]
    if len(body) > budget:
        trimmed = body[: max(0, budget - 1)].rstrip() + "…"
    else:
        trimmed = body
    return f"{trimmed}{suffix}"[:MAX_CAPTION_LEN]


def find_ffmpeg() -> str | None:
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    tools = HERE.parent / "tools"
    if tools.exists():
        for exe in sorted(tools.glob("ffmpeg-*/bin/ffmpeg*")):
            if exe.is_file():
                return str(exe)
    return None


def prepare_cover_jpg(name: str, video: Path, tmp_dir: Path) -> tuple[Path, str]:
    cover_jpg = tmp_dir / f"{name}_cover.jpg"
    portrait_png = HERE / "thumbnails" / f"{name}_portrait.png"
    if portrait_png.exists():
        with Image.open(portrait_png) as im:
            if im.mode != "RGB":
                im = im.convert("RGB")
            im.save(cover_jpg, "JPEG", quality=95)
        return cover_jpg, portrait_png.name

    ff = find_ffmpeg()
    if not ff:
        sys.exit(
            f"Missing portrait thumbnail ({portrait_png}) and ffmpeg was not found to extract a cover frame. "
            f"Run `python thumbs.py stories/{name}.json` first."
        )
    r = subprocess.run(
        [ff, "-y", "-ss", "1.5", "-i", str(video), "-frames:v", "1", "-q:v", "2", str(cover_jpg)],
        capture_output=True,
    )
    if r.returncode != 0 or not cover_jpg.exists():
        sys.exit(f"Failed to extract cover frame from {video}: {r.stderr.decode(errors='ignore')[-400:]}")
    return cover_jpg, "video_frame"


def upload_story(cl: Client | None, story_path: Path, args) -> dict | None:
    name = story_path.stem
    out_dir = Path(args.out)
    video = out_dir / f"{name}.mp4"
    record = out_dir / f"{name}_insta_uploaded.json"

    if not video.exists():
        sys.exit(f"Render first: {video} not found.")
    if record.exists() and not args.force and not args.dry_run:
        sys.exit(f"Already uploaded to Instagram ({record.name}). Use --force to upload again.")

    story = json.loads(story_path.read_text(encoding="utf-8"))
    meta = story.get("meta", {})
    caption = build_caption(meta)
    comment_text = meta.get("pinned_comment", "").strip()

    if args.dry_run:
        thumb = HERE / "thumbnails" / f"{name}_portrait.png"
        print(f"[DRY RUN] story:   {story_path}")
        print(f"[DRY RUN] video:   {video}")
        print(f"[DRY RUN] cover:   {thumb if thumb.exists() else 'fallback video frame'}")
        print(f"[DRY RUN] caption ({len(caption)} chars):\n{caption}")
        if comment_text and not args.no_comment:
            print(f"[DRY RUN] comment: {comment_text}")
        return None

    assert cl is not None
    with tempfile.TemporaryDirectory() as tmp:
        cover_jpg, cover_src = prepare_cover_jpg(name, video, Path(tmp))
        print(f"Uploading {video.name} to Instagram Reels (cover: {cover_src})...")
        media = cl.clip_upload(
            path=video,
            caption=caption,
            thumbnail=cover_jpg,
            show_preview_in_feed=not args.no_feed_preview,
        )

    code = getattr(media, "code", None)
    reel_url = f"https://www.instagram.com/reel/{code}/" if code else None
    print("Instagram uploaded:", reel_url or media.id)

    result = {
        "media_id": str(media.id),
        "media_pk": str(media.pk),
        "code": code,
        "url": reel_url,
        "cover": cover_src,
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }

    if comment_text and not args.no_comment:
        try:
            cl.media_comment(media.id, comment_text)
            result["comment_posted"] = True
        except Exception as e:
            print(f"Instagram comment skipped: {e}")

    out_dir.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(result)
    return result


def main():
    ap = argparse.ArgumentParser(description="Upload rendered story Reels to Instagram.")
    ap.add_argument("stories", nargs="*", help="Story JSON path(s), e.g. stories/story1.json")
    ap.add_argument("--out", default=str(HERE / "out"), help="Output directory (default: shorts/out)")
    ap.add_argument("--force", action="store_true", help="Re-upload even if *_insta_uploaded.json exists")
    ap.add_argument("--login", action="store_true", help="Login / refresh Instagram session and exit")
    ap.add_argument("--browser-login", action="store_true", help="Open Chrome/Edge to log in via Instagram web and save session")
    ap.add_argument("--code", default="", help="2FA verification code")
    ap.add_argument("--sessionid", default="", help="Instagram browser sessionid cookie (optional fallback)")
    ap.add_argument("--no-comment", action="store_true", help="Do not post pinned_comment as first comment")
    ap.add_argument("--no-feed-preview", action="store_true", help="Do not show Reel preview on profile grid")
    ap.add_argument("--dry-run", action="store_true", help="Validate inputs and print caption without uploading")
    ap.add_argument("--delay", type=float, default=5.0, help="Seconds to wait between multiple uploads (default: 5)")
    args = ap.parse_args()

    if args.login or args.browser_login or (args.sessionid and not args.stories):
        cl = get_client(
            force_login=True,
            code=args.code,
            sessionid=args.sessionid,
            browser_login=args.browser_login,
        )
        uname = cl.username
        try:
            uname = cl.account_info().username or uname
        except Exception:
            pass
        print(f"Instagram login OK as @{uname} (session saved to {SESSION_FILE.name}).")
        return

    if not args.stories:
        ap.error("Provide at least one story JSON (e.g. stories/story1.json) or use --login / --browser-login.")

    story_paths = [resolve_story(s) for s in args.stories]
    cl = None if args.dry_run else get_client(code=args.code, sessionid=args.sessionid)

    for idx, sp in enumerate(story_paths):
        upload_story(cl, sp, args)
        if not args.dry_run and idx < len(story_paths) - 1 and args.delay > 0:
            time.sleep(args.delay)


if __name__ == "__main__":
    main()
