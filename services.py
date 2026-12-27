import time
import uuid
import socket
import random
import threading
from pathlib import Path
import requests
import jwt as pyjwt
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

from config import (
    LOGIN, CLIENT, OB, VER, REGION, Key, Iv, ACCOUNTS_FILE,
    FIELD_57, FIELD_74, FIELD_77, FIELD_94, FIELD_102_HEX,
    FIELD_106, FIELD_107, FIELD_108_HEX,
    state_lock, activity_log, metrics, accounts_pool, bot_queue
)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

COLORS = ["FF6B6B", "4ECDC4", "45B7D1", "96CEB4", "FFD93D", "FF8C42", "5F9EA0", "66CC66"]
BANNERS = [902000306, 902000305, 902000017, 902000011, 902000091, 902000207]
AVATARS = [902055033, 902055004, 902055031, 902055001, 902055032, 902055006]


def record_event(kind, message):
    entry = {
        "time": time.strftime("%H:%M:%S"),
        "kind": kind,
        "message": message,
    }
    with state_lock:
        activity_log.insert(0, entry)
        if len(activity_log) > 120:
            activity_log.pop()
        if kind == "success":
            metrics["actions_sent"] += 1
        elif kind == "error":
            metrics["failed_count"] += 1


class ProtobufHelper:
    @staticmethod
    def vi(n):
        out = []
        while True:
            b = n & 0x7F
            n >>= 7
            if n:
                b |= 0x80
            out.append(b)
            if not n:
                return bytes(out)

    @staticmethod
    def rv(buf, idx):
        res = shift = 0
        while idx < len(buf):
            b = buf[idx]
            idx += 1
            res |= (b & 0x7F) << shift
            if not (b & 0x80):
                return res, idx
            shift += 7
        return res, idx

    @classmethod
    def enc(cls, fields):
        out = bytearray()
        for k, v in fields.items():
            if isinstance(v, bool):
                out += cls.vi((k << 3) | 0) + cls.vi(int(v))
            elif isinstance(v, int):
                out += cls.vi((k << 3) | 0) + cls.vi(v)
            elif isinstance(v, dict):
                nested = cls.enc(v)
                out += cls.vi((k << 3) | 2) + cls.vi(len(nested)) + nested
            else:
                raw = v.encode() if isinstance(v, str) else bytes(v)
                out += cls.vi((k << 3) | 2) + cls.vi(len(raw)) + raw
        return bytes(out)

    @classmethod
    def dec(cls, buf):
        parsed = {}
        i = 0
        n = len(buf)
        while i < n:
            try:
                tag, i = cls.rv(buf, i)
            except Exception:
                break
            if tag == 0:
                i += 1
                continue
            field_num, wire_type = (tag >> 3, tag & 7)
            try:
                if wire_type == 0:
                    val, i = cls.rv(buf, i)
                elif wire_type == 2:
                    ln, i = cls.rv(buf, i)
                    if ln < 0 or i + ln > n:
                        break
                    val = buf[i:i + ln]
                    i += ln
                elif wire_type == 5:
                    if i + 4 > n:
                        break
                    val = buf[i:i + 4]
                    i += 4
                elif wire_type == 1:
                    if i + 8 > n:
                        break
                    val = buf[i:i + 8]
                    i += 8
                else:
                    i += 1
                    continue
            except Exception:
                i += 1
                continue
            parsed.setdefault(field_num, []).append(val)
        return parsed


def aes_encrypt(data, key=Key, iv=Iv):
    return AES.new(key, AES.MODE_CBC, iv).encrypt(pad(data, 16))


def aes_decrypt(data, key=Key, iv=Iv):
    try:
        return unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(data), 16)
    except Exception:
        return None


def build_framed_packet(hex_payload, packet_type, key=Key, iv=Iv):
    enc = aes_encrypt(bytes.fromhex(hex_payload), key, iv).hex()
    length_hex = hex(len(enc) // 2)[2:]
    if len(length_hex) == 1:
        length_hex = "0" + length_hex
    prefix_map = {2: "000000", 3: "00000", 4: "0000", 5: "000"}
    header = packet_type + prefix_map.get(len(length_hex), "0000")
    return bytes.fromhex(header + length_hex + enc)


def build_login_blob(oid, access_token, gld=False):
    fields = {
        3: time.strftime("%Y-%m-%d %H:%M:%S"),
        4: "free fire",
        5: 1,
        7: VER,
        8: "Android OS 9 / API-28 (PQ3A.190605.09022056/3793265)",
        9: "Handheld",
        10: "Verizon",
        11: "WIFI",
        12: 1280,
        13: 720,
        14: "240",
        15: "x86-64 SSE3 SSE4.1 SSE4.2 AVX | 2865 | 4",
        16: 7971,
        17: "Adreno (TM) 750",
        18: "OpenGL ES 3.1 v1",
        19: f"Google|{uuid.uuid4()}",
        20: f"{random.randint(103, 223)}.{random.randint(10, 250)}.{random.randint(10, 250)}.{random.randint(10, 250)}",
        21: "en",
        22: oid,
        23: "4",
        24: "Handheld",
        25: "Xiaomi 2210132C",
        26: REGION,
        29: access_token,
        30: 1,
        41: "Verizon",
        42: "WIFI",
        57: FIELD_57,
        60: 51606,
        61: 48000,
        62: 2519,
        63: 726,
        64: 24030,
        65: 28234,
        66: 50282,
        67: 51606,
        73: 2,
        74: FIELD_74,
        76: 1,
        77: FIELD_77,
        78: 3,
        79: 2,
        81: "64",
        83: "2019121489",
        85: 3,
        86: "OpenGLES2",
        87: 4095,
        88: 4,
        92: 7210,
        93: "android",
        94: FIELD_94,
        95: 21111207,
        96: '{"cur_rate":null,"support_etc2":false}',
        97: 1,
        99: "0" if gld else "4",
        100: "4",
        102: bytes.fromhex(FIELD_102_HEX),
        104: 43321,
        105: 1,
        106: FIELD_106,
        107: FIELD_107,
        108: bytes.fromhex(FIELD_108_HEX),
    }
    if gld:
        fields[90] = "Cairo"
        fields[91] = "C"
        fields[103] = 1
    return aes_encrypt(ProtobufHelper.enc(fields), Key, Iv)


def req_headers(bearer=None, host=None):
    h = {
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Connection": "Keep-Alive",
        "Accept-Encoding": "gzip",
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
        "X-GA-SV": str(int(time.time())),
        "X-GA": "v1 1",
        "ReleaseVersion": OB,
    }
    if bearer:
        h["Authorization"] = f"Bearer {bearer}"
    if host:
        h["Host"] = host
    return h


def oauth_guest(uid, pw):
    endpoints = [
        "https://100067.connect.garena.com/oauth/guest/token/grant",
        "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant",
    ]
    headers = {
        "User-Agent": "GarenaMSDK/4.0.42(Redmi 2404ARN45A ;Android 13;en;IN;app 2.132.0 2019118721;)",
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "Content-Type": "application/x-www-form-urlencoded",
        "Connection": "Keep-Alive",
    }
    form = {
        "uid": str(uid).strip(),
        "password": str(pw).strip(),
        "response_type": "token",
        "client_type": "2",
        "client_secret": "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
        "client_id": "100067",
    }
    for url in endpoints:
        try:
            r = requests.post(url, headers=headers, data=form, timeout=15, verify=False)
            if r.status_code == 200:
                j = r.json()
                d = j.get("data", j) if isinstance(j, dict) else {}
                if isinstance(d, dict) and d.get("access_token") and d.get("open_id"):
                    return d, None
        except Exception:
            pass
    return None, "OAuth failed or unreachable"


class WebAccountSession:
    def __init__(self, uid, pw):
        self.uid = str(uid).strip()
        self.pw = str(pw).strip()
        self.label = f"Acc-{self.uid[-4:]}"
        self.aid = None
        self.jwt = None
        self.key = Key
        self.iv = Iv
        self.ts = int(time.time()) * 1_000_000_000
        self.online_addr = None
        self.whisper_addr = None
        self.game_sock = None
        self.connected = False
        self.lock = threading.Lock()

    def authenticate_and_connect(self):
        oauth, err = oauth_guest(self.uid, self.pw)
        if not oauth:
            record_event("error", f"{self.label}: {err}")
            return False

        oid = oauth["open_id"]
        at = oauth["access_token"]
        blob = build_login_blob(oid, at, gld=False)
        blob_gld = build_login_blob(oid, at, gld=True)

        try:
            r_major = requests.post(f"{LOGIN}/MajorLogin", data=blob, headers=req_headers(), timeout=15, verify=False)
            if r_major.status_code != 200:
                record_event("error", f"{self.label}: MajorLogin HTTP {r_major.status_code}")
                return False
        except Exception as e:
            record_event("error", f"{self.label}: MajorLogin error ({e})")
            return False

        parsed_major = None
        for off in range(0, min(200, max(0, len(r_major.content) - 32))):
            f = ProtobufHelper.dec(r_major.content[off:])
            if 8 in f and f[8] and bytes(f[8][0][:3]) == b"eyJ":
                parsed_major = f
                break
        if not parsed_major:
            record_event("error", f"{self.label}: Invalid MajorLogin token")
            return False

        self.jwt = parsed_major[8][0].decode()
        self.aid = int(pyjwt.decode(self.jwt, options={"verify_signature": False}).get("account_id"))
        if 21 in parsed_major:
            try:
                self.ts = int(parsed_major[21][0])
            except Exception:
                pass
        if 22 in parsed_major and 23 in parsed_major:
            k, iv = bytes(parsed_major[22][0]), bytes(parsed_major[23][0])
            if len(k) == 16 and len(iv) == 16:
                self.key, self.iv = k, iv

        try:
            host = CLIENT.split("//", 1)[1].split("/", 1)[0]
            r_gld = requests.post(
                f"{CLIENT}/GetLoginData",
                data=blob_gld,
                headers=req_headers(bearer=self.jwt, host=host),
                timeout=15,
                verify=False,
            )
            if r_gld.status_code == 200:
                for off in range(0, min(64, max(0, len(r_gld.content) - 16))):
                    dec = aes_decrypt(r_gld.content[off:], self.key, self.iv)
                    if dec:
                        fg = ProtobufHelper.dec(dec)
                        if 4 in fg:
                            try:
                                self.label = fg[4][0].decode("utf-8")
                            except Exception:
                                pass
                        if 14 in fg:
                            self.online_addr = fg[14][0].decode()
                        if 32 in fg:
                            self.whisper_addr = fg[32][0].decode()
                        if self.online_addr:
                            break
        except Exception as e:
            record_event("error", f"{self.label}: GetLoginData error ({e})")
            return False

        if not self.online_addr or ":" not in self.online_addr:
            record_event("error", f"{self.label}: Missing game address")
            return False

        ip, port_str = self.online_addr.rsplit(":", 1)
        try:
            sock = socket.create_connection((ip, int(port_str)), timeout=10)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            enc_tok = aes_encrypt(self.jwt.encode(), self.key, self.iv).hex()
            auth_hex = f"{random.randint(101, 149):02x}15{int(self.aid):016x}{int(self.ts):08x}00000000{int(time.time()):08x}{len(enc_tok)//2:08x}{enc_tok}"
            sock.sendall(bytes.fromhex(auth_hex))
            self.game_sock = sock
            self.connected = True
            with state_lock:
                metrics["connected_count"] += 1
            record_event("info", f"تم اتصال الحساب {self.label}")
            return True
        except Exception as e:
            record_event("error", f"{self.label}: Socket error ({e})")
            return False

    def send_raw_packet(self, hex_payload, pkt_type="0515"):
        with self.lock:
            if not self.connected or not self.game_sock:
                return False
            try:
                pkt = build_framed_packet(hex_payload, pkt_type, self.key, self.iv)
                self.game_sock.sendall(pkt)
                return True
            except Exception:
                self.connected = False
                return False


def load_saved_accounts():
    accounts_pool.clear()
    path = Path(__file__).with_name(ACCOUNTS_FILE)
    if not path.exists():
        path.write_text("# UID:PASSWORD
", encoding="utf-8")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for sep in (":", "|", ","):
            if sep in line:
                u, p = [x.strip() for x in line.split(sep, 1)]
                if u.isdigit() and p:
                    accounts_pool.append((u, p))
                break
    with state_lock:
        metrics["accounts_count"] = len(accounts_pool)
    return list(accounts_pool)


def append_account(uid, pw):
    path = Path(__file__).with_name(ACCOUNTS_FILE)
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{uid.strip()}:{pw.strip()}
")
    return load_saved_accounts()


def start_sessions_background():
    def _runner():
        accs = load_saved_accounts()
        for uid, pw in accs:
            sess = WebAccountSession(uid, pw)
            if sess.authenticate_and_connect():
                bot_queue.put(sess)
            time.sleep(0.5)

    threading.Thread(target=_runner, daemon=True).start()


def trigger_action(action_type, params):
    if bot_queue.empty():
        record_event("error", f"لا توجد جلسات متصلة لتنفيذ ({action_type})")
        return False, "لا توجد جلسات حسابات نشطة حالياً. أضف حساباً وابدأ الاتصال."

    sess = bot_queue.get()
    try:
        if action_type == "friend_request":
            target_uid = int(params["target_uid"])
            note = str(params.get("note", "")).strip()
            payload_fields = {
                1: 14,
                2: {
                    1: target_uid,
                    2: REGION,
                },
            }
            if note:
                payload_fields[2][4] = note
            payload = ProtobufHelper.enc(payload_fields).hex()
            ok = sess.send_raw_packet(payload, "0515")
            if ok:
                record_event("success", f"إرسال طلب صداقة إلى UID {target_uid} عبر {sess.label}")
                return True, "تم إرسال طلب الصداقة بنجاح"
            return False, "فشل إرسال حزمة طلب الصداقة"

        elif action_type == "invite":
            target_uid = int(params["target_uid"])
            size = int(params.get("size", 4))
            avatar = random.choice(AVATARS)
            payload = ProtobufHelper.enc({
                1: 33,
                2: {1: target_uid, 2: "WEB", 3: 1, 4: size, 16: 1, 18: 306, 24: avatar},
            }).hex()
            ok = sess.send_raw_packet(payload, "0515")
            if ok:
                record_event("success", f"إرسال دعوة إلى {target_uid} (حجم {size}) عبر {sess.label}")
                return True, "تم إرسال الدعوة بنجاح"
            return False, "فشل إرسال حزمة الدعوة"

        elif action_type == "emote":
            target_uid = int(params["target_uid"])
            emote_id = int(params["emote_id"])
            payload = ProtobufHelper.enc({
                1: 21,
                2: {1: 804266880, 2: 909000001, 5: {1: target_uid, 3: emote_id}},
            }).hex()
            ok = sess.send_raw_packet(payload, "0515")
            if ok:
                record_event("success", f"إرسال إيموت {emote_id} إلى {target_uid} عبر {sess.label}")
                return True, "تم إرسال الإيموت بنجاح"
            return False, "فشل إرسال حزمة الإيموت"

        elif action_type == "ghost":
            team_id = int(params["team_id"])
            ghost_name = str(params["ghost_name"]).strip()
            sq = str(params.get("sq", "1")).strip()
            color = random.choice(COLORS)
            payload = ProtobufHelper.enc({
                1: 61,
                2: {
                    1: team_id,
                    2: {1: team_id, 2: 1159, 3: f"[b][c][{color}]{ghost_name}", 5: 12, 6: 999, 7: 1},
                    3: sq,
                },
            }).hex()
            ok = sess.send_raw_packet(payload, "0515")
            if ok:
                record_event("success", f"تفعيل Ghost باسم {ghost_name} للغرفة {team_id}")
                return True, "تم إرسال أمر Ghost بنجاح"
            return False, "فشل إرسال أمر Ghost"

        elif action_type == "message":
            team_id = int(params["team_id"])
            text = str(params["message"]).strip()
            color = random.choice(COLORS)
            banner = random.choice(BANNERS)
            inner = ProtobufHelper.enc({
                1: team_id,
                2: team_id,
                4: f"[b][c][{color}]{text}",
                5: int(time.time()),
                7: 2,
                8: 904990072,
                9: {1: "WEB-PANEL", 2: banner, 4: 330, 8: "WEB-PANEL", 10: 1, 11: 1},
                10: "en",
            })
            full_hex = "080112" + ProtobufHelper.vi(len(inner)).hex() + inner.hex()
            ok = sess.send_raw_packet(full_hex, "1215")
            if ok:
                record_event("success", f"إرسال رسالة إلى الغرفة {team_id} عبر {sess.label}")
                return True, "تم إرسال الرسالة بنجاح"
            return False, "فشل إرسال الرسالة"

        return False, "نوع عملية غير معروف"
    finally:
        if sess.connected:
            bot_queue.put(sess)
