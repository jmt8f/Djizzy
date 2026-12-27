async function setSession(active) {
  const uid = document.getElementById("targetUidInput").value.trim();
  const res = await fetch("/api/session", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ active, target_uid: uid })
  });
  const data = await res.json();
  const banner = document.getElementById("sessionBanner");
  if (data.ok) {
    banner.textContent = data.active
      ? `الحالة: نشط (الهدف: ${data.target_uid || "غير محدد"})`
      : "الحالة: متوقف";
  } else {
    banner.textContent = `تنبيه: ${data.error || "تعذر التحديث"}`;
  }
}

async function addAccount() {
  const uid = document.getElementById("newAccUid").value.trim();
  const pw = document.getElementById("newAccPw").value.trim();
  const res = await fetch("/api/accounts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ uid, password: pw })
  });
  const data = await res.json();
  if (data.ok) {
    document.getElementById("newAccUid").value = "";
    document.getElementById("newAccPw").value = "";
    refreshState();
  } else {
    alert(data.error || "فشل حفظ الحساب");
  }
}

async function connectAll() {
  await fetch("/api/connect", { method: "POST" });
  setTimeout(refreshState, 800);
}

async function runOp(kind) {
  let payload = { action: kind };
  if (kind === "friend_request") {
    payload.target_uid = document.getElementById("friendUid").value.trim();
    payload.note = document.getElementById("friendNote").value.trim();
  } else if (kind === "invite") {
    payload.target_uid = document.getElementById("invUid").value.trim();
    payload.size = document.getElementById("invSize").value;
  } else if (kind === "emote") {
    payload.target_uid = document.getElementById("emoUid").value.trim();
    payload.emote_id = document.getElementById("emoId").value.trim();
  } else if (kind === "message") {
    payload.team_id = document.getElementById("msgTeam").value.trim();
    payload.message = document.getElementById("msgText").value.trim();
  } else if (kind === "ghost") {
    payload.team_id = document.getElementById("ghTeam").value.trim();
    payload.ghost_name = document.getElementById("ghName").value.trim();
  }

  const res = await fetch("/api/action", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  const data = await res.json();
  refreshState();
  if (!data.ok && data.message) {
    alert(data.message);
  }
}

async function refreshState() {
  try {
    const res = await fetch("/api/state");
    const data = await res.json();
    document.getElementById("mAccounts").textContent = data.metrics.accounts_count;
    document.getElementById("mConnected").textContent = data.metrics.connected_count;
    document.getElementById("mSent").textContent = data.metrics.actions_sent;
    document.getElementById("mFailed").textContent = data.metrics.failed_count;

    const list = document.getElementById("logList");
    if (!data.logs || data.logs.length === 0) {
      list.innerHTML = '<div class="log-empty">لا توجد أحداث بعد.</div>';
      return;
    }
    list.innerHTML = data.logs.map(item => {
      const cls = item.kind === "success" ? "badge-ok" : (item.kind === "error" ? "badge-err" : "badge-info");
      return `<div class="log-row"><span>[${item.time}]</span><span class="${cls}">${item.kind.toUpperCase()}</span><span>${item.message}</span></div>`;
    }).join("");
  } catch (e) {}
}

setInterval(refreshState, 2000);
refreshState();
