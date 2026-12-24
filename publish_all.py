import os, time, json, requests
from datetime import datetime, timedelta, timezone
from urllib.parse import urlunparse
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def make_url(host_parts, path_parts, query=""):
    host = ".".join(host_parts)
    path = "/" + "/".join(str(p).strip("/") for p in path_parts if p)
    return urlunparse(("https", host, path, "", query, ""))

meta = json.load(open("video_meta.json", encoding="utf-8"))
video_path = "vlsi_ocean_ready.mp4"
yt_link = ""

# Set to "instagram" for Instagram Reel only, or "youtube,instagram,linkedin" for all platforms
TARGETS = {t.strip().lower() for t in os.environ.get("PUBLISH_TARGETS", "instagram").split(",")}

# 1. PUBLISH TO YOUTUBE SHORTS
if "youtube" in TARGETS:
    try:
        creds = Credentials.from_authorized_user_info(json.loads(os.environ["YOUTUBE_TOKEN"]))
        youtube = build("youtube", "v3", credentials=creds)
        body_data = dict(
            snippet=dict(
                title=meta["title"][:95],
                description=meta.get("yt_description", meta["ig_caption"]),
                tags=meta["tags"],
                categoryId="27"
            ),
            status=dict(privacyStatus="public")
        )
        vid_res = youtube.videos().insert(
            part="snippet,status",
            body=body_data,
            media_body=MediaFileUpload(video_path, chunksize=-1, resumable=True)
        ).execute()
        vid_id = vid_res.get("id")
        yt_link = make_url(["youtu", "be"], [vid_id])
        youtube.captions().insert(
            part="snippet",
            body=dict(snippet=dict(videoId=vid_id, language="en", name="English", isDraft=False)),
            media_body=MediaFileUpload("captions.srt", mimetype="application/octet-stream")
        ).execute()
        print("5A. PUBLISHED YOUTUBE SHORT:", yt_link, flush=True)
    except Exception as e:
        print("5A. YouTube note:", e, flush=True)

# 2. PUBLISH TO INSTAGRAM REELS (Via Temporary GitHub Release Asset URL + Meta Graph API)
if "instagram" in TARGETS:
    try:
        ig_user_id = os.environ["IG_USER_ID"].strip()
        ig_token = os.environ["IG_ACCESS_TOKEN"].strip()
        gh_token = os.environ["GITHUB_TOKEN"].strip()
        repo = os.environ["GITHUB_REPOSITORY"].strip()

        tag_name = f"reel-{int(time.time())}"
        gh_api_releases = make_url(["api", "github", "com"], ["repos", repo, "releases"])
        rel_headers = {"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"}
        rel_resp = requests.post(
            gh_api_releases,
            headers=rel_headers,
            json={"tag_name": tag_name, "name": tag_name, "prerelease": True}
        )
        rel_res = rel_resp.json()
        if "upload_url" not in rel_res:
            raise RuntimeError(f"GitHub release failed ({rel_resp.status_code}): {rel_res}")
        upload_url = rel_res["upload_url"].split("{")[0]

        with open(video_path, "rb") as vf:
            asset_res = requests.post(
                upload_url,
                headers={"Authorization": f"Bearer {gh_token}", "Content-Type": "video/mp4"},
                params={"name": video_path},
                data=vf.read()
            ).json()
        public_mp4_url = asset_res["browser_download_url"]
        print("5B. Hosted public MP4 for Instagram:", public_mp4_url, flush=True)

        media_url = make_url(["graph", "facebook", "com"], ["v21.0", ig_user_id, "media"])
        c_res = requests.post(
            media_url,
            data={
                "media_type": "REELS",
                "video_url": public_mp4_url,
                "caption": meta["ig_caption"],
                "share_to_feed": "true",
                "access_token": ig_token
            }
        ).json()
        creation_id = c_res.get("id")
        if creation_id:
            for _ in range(18):
                time.sleep(10)
                status_url = make_url(["graph", "facebook", "com"], ["v21.0", creation_id])
                st = requests.get(status_url, params={"fields": "status_code", "access_token": ig_token}).json()
                if st.get("status_code") == "FINISHED":
                    break
            pub_url = make_url(["graph", "facebook", "com"], ["v21.0", ig_user_id, "media_publish"])
            pub_res = requests.post(pub_url, data={"creation_id": creation_id, "access_token": ig_token}).json()
            print("5B. PUBLISHED INSTAGRAM REEL:", pub_res, flush=True)
        else:
            print("5B. Instagram container note:", c_res, flush=True)
    except Exception as e:
        print("5B. Instagram note:", e, flush=True)

# 3. PUBLISH TO LINKEDIN (Auto-Updating Active YYYYMM Version Header)
if "linkedin" in TARGETS:
    try:
        li_token = os.environ["LINKEDIN_ACCESS_TOKEN"].strip()
        active_li_ver = (datetime.now(timezone.utc) - timedelta(days=30)).strftime("%Y%m")
        li_headers = {
            "Authorization": f"Bearer {li_token}",
            "Linkedin-Version": active_li_ver,
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json"
        }
        me_url = make_url(["api", "linkedin", "com"], ["v2", "userinfo"])
        me_res = requests.get(me_url, headers={"Authorization": f"Bearer {li_token}"}).json()
        author_urn = f"urn:li:person:{me_res['sub']}"

        file_size = os.path.getsize(video_path)
        init_url = make_url(["api", "linkedin", "com"], ["rest", "videos"], query="action=initializeUpload")
        init_body = {
            "initializeUploadRequest": {
                "owner": author_urn,
                "fileSizeBytes": file_size,
                "uploadCaptions": False,
                "uploadThumbnail": False
            }
        }
        init_resp = requests.post(init_url, headers=li_headers, json=init_body)
        if init_resp.status_code != 200:
            raise RuntimeError(f"Init failed ({init_resp.status_code}): {init_resp.text}")
        init_val = init_resp.json()["value"]
        video_urn = init_val["video"]
        upload_instructions = init_val["uploadInstructions"]

        etags = []
        with open(video_path, "rb") as vf:
            for part in upload_instructions:
                vf.seek(part["firstByte"])
                chunk = vf.read(part["lastByte"] - part["firstByte"] + 1)
                up_r = requests.put(part["uploadUrl"], headers={"Content-Type": "application/octet-stream"}, data=chunk)
                etags.append(up_r.headers.get("ETag", "").strip('"'))

        fin_url = make_url(["api", "linkedin", "com"], ["rest", "videos"], query="action=finalizeUpload")
        fin_body = {
            "finalizeUploadRequest": {
                "video": video_urn,
                "uploadToken": "",
                "uploadedPartIds": etags
            }
        }
        requests.post(fin_url, headers=li_headers, json=fin_body)
        time.sleep(8)

        posts_url = make_url(["api", "linkedin", "com"], ["rest", "posts"])
        post_body = {
            "author": author_urn,
            "commentary": meta["linkedin_post"],
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "content": {"media": {"title": meta["title"].replace(" #Shorts", "")[:95], "id": video_urn}},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False
        }
        post_resp = requests.post(posts_url, headers=li_headers, json=post_body)
        print("5C. PUBLISHED LINKEDIN VIDEO POST:", post_resp.status_code, post_resp.headers.get("x-restli-id", post_resp.text), flush=True)
    except Exception as e:
        print("5C. LinkedIn note:", e, flush=True)

with open("history.txt", "a", encoding="utf-8") as h:
    h.write(f"{meta['title']} | {yt_link}\n")
