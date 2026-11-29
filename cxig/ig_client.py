import time
import requests

# Instagram API with Unified Login: system-user token, IG account id in path (/me is the system user).
API = "https://graph.facebook.com/v27.0"


class IGError(RuntimeError):
    pass


class IGClient:
    def __init__(self, token, ig_user_id, session=None, sleep=time.sleep, poll_tries=30, poll_every=5):
        self.token = token
        self.ig = ig_user_id
        self.s = session or requests
        self.sleep = sleep
        self.poll_tries, self.poll_every = poll_tries, poll_every

    def _check(self, resp):
        data = resp.json()
        if resp.status_code >= 400 or "error" in data:
            msg = data.get("error", {}).get("message", f"HTTP {resp.status_code}")
            raise IGError(msg)
        return data

    def _post(self, path, **data):
        data["access_token"] = self.token
        return self._check(self.s.post(f"{API}/{path}", data=data, timeout=60))

    def _wait_finished(self, container_id):
        for _ in range(self.poll_tries):
            r = self._check(self.s.get(
                f"{API}/{container_id}",
                params={"fields": "status_code", "access_token": self.token}, timeout=60))
            status = r.get("status_code")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise IGError(f"container status {status}")
            self.sleep(self.poll_every)
        raise IGError("timed out waiting for container")

    def publish_carousel(self, image_urls, caption) -> str:
        children = [
            self._post(f"{self.ig}/media", image_url=u, is_carousel_item="true")["id"]
            for u in image_urls
        ]
        parent = self._post(f"{self.ig}/media", media_type="CAROUSEL",
                            children=",".join(children), caption=caption)["id"]
        self._wait_finished(parent)
        return self._post(f"{self.ig}/media_publish", creation_id=parent)["id"]
