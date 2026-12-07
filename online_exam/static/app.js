(function () {
  "use strict";

  // ---------- Flash auto-dismiss ----------
  document.querySelectorAll(".flash").forEach((el) => {
    setTimeout(() => {
      el.style.transition = "opacity .4s, transform .4s";
      el.style.opacity = "0";
      el.style.transform = "translateY(-8px)";
      setTimeout(() => el.remove(), 400);
    }, 4200);
  });

  // ---------- CSRF helper ----------
  function getCSRF() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.content) return meta.content;
    const inp = document.querySelector('input[name="csrf_token"]');
    return inp ? inp.value : "";
  }

  // ---------- Exam logic ----------
  const root = document.getElementById("examRoot");
  if (!root) return;

  const questionId = parseInt(root.dataset.questionId, 10);
  const remaining = root.dataset.remaining !== "" ? parseInt(root.dataset.remaining, 10) : null;

  const options = root.querySelectorAll(".option-card");
  const nextBtn = document.getElementById("nextBtn");
  const clearBtn = document.getElementById("clearBtn");
  const timerEl = document.getElementById("timer");
  const timerBox = document.getElementById("timerBox");

  let selected = null;
  let submitted = false;
  let timerInterval = null;
  let retries = 0;

  // Skip beforeunload during internal navigation (Next, timeout, auto-submit)
  let isInternalNavigation = false;

  // ------- Option selection -------
  options.forEach((btn) => {
    btn.addEventListener("click", () => {
      if (submitted) return;
      options.forEach((b) => b.classList.remove("selected"));
      btn.classList.add("selected");
      selected = parseInt(btn.dataset.optId, 10);
      nextBtn.disabled = false;
      clearBtn.disabled = false;
    });
  });

  clearBtn && clearBtn.addEventListener("click", () => {
    if (submitted) return;
    options.forEach((b) => b.classList.remove("selected"));
    selected = null;
    nextBtn.disabled = true;
    clearBtn.disabled = true;
  });

  // ------- Submit answer -------
  function submitAnswer({ timeout = false } = {}) {
    if (submitted) return;
    submitted = true;
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
    if (nextBtn) nextBtn.disabled = true;
    if (clearBtn) clearBtn.disabled = true;

    fetch("/exam/answer", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
      credentials: "same-origin",
      body: JSON.stringify({
        question_id: questionId,
        option_id: timeout ? null : selected,
        timeout: timeout,
      }),
    })
      .then((res) => {
        const ct = res.headers.get("content-type") || "";
        if (!ct.includes("application/json")) throw new Error("Non-JSON");
        return res.json();
      })
      .then((data) => {
        isInternalNavigation = true;
        if (data.redirect) window.location.href = data.redirect;
        else window.location.href = "/exam/question";
      })
      .catch(() => {
        retries += 1;
        if (retries <= 2) {
          submitted = false;
          setTimeout(() => submitAnswer({ timeout }), 1200);
        } else {
          isInternalNavigation = true;
          window.location.href = "/exam/question";
        }
      });
  }

  nextBtn && nextBtn.addEventListener("click", () => {
    if (nextBtn.disabled) return;
    submitAnswer();
  });

  // ------- Countdown timer -------
  // Only count down if the server told us a remaining time.
  // If `remaining` is null (timer not started / disabled), do nothing —
  // no auto-submit, no counting.
  if (remaining !== null && timerEl) {
    let secs = remaining;
    const tick = () => {
      timerEl.textContent = Math.max(0, secs);
      if (secs <= 5 && timerBox) timerBox.classList.add("danger");
      else if (secs <= 15 && timerBox) timerBox.classList.add("warn");
      if (secs <= 0) {
        if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
        submitAnswer({ timeout: true });
        return;
      }
      secs -= 1;
    };
    tick();
    timerInterval = setInterval(tick, 1000);
  }

  // ==================== PROCTORING MONITORING ====================
  const MONITOR_URL = "/exam/monitor/event";
  const EVIDENCE_URL = "/exam/monitor/evidence/";
  const HEARTBEAT_URL = "/exam/monitor/heartbeat";

  let cameraStream = null;
  let faceCheckInterval = null;

  async function sendEvent(type, severity = "low", duration = 0, extra = null) {
    try {
      const body = { event_type: type, severity, duration };
      if (extra) body.extra = extra;
      const res = await fetch(MONITOR_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRFToken": getCSRF() },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (data.auto_submitted && data.redirect) {
        isInternalNavigation = true;
        window.location.href = data.redirect;
        return null;
      }
      if (data.violation_count !== undefined) {
        showWarning(type, data.violation_count, extra);
      }
      return data;
    } catch (e) { return null; }
  }

  function showWarning(type, count, extra) {
    const box = document.getElementById("monitorWarning");
    if (!box) return;
    const labels = {
      tab_switch: "Tab switch detected",
      window_blur: "Window focus lost",
      page_reload_attempt: "Reload attempt detected",
      copy_attempt: "Copy attempt logged",
      paste_attempt: "Paste attempt logged",
      right_click: "Right-click logged",
      face_missing: "Face not visible",
      multiple_faces: extra ? `${extra} people detected in camera` : "Multiple people detected",
      camera_denied: "Camera permission denied",
      camera_interrupted: "Camera interrupted",
    };
    box.textContent = `⚠️ ${labels[type] || type} — ${count} time(s)`;
    box.style.display = "block";
    setTimeout(() => { box.style.display = "none"; }, 5000);
  }

  // ------- Tab switch (Page Visibility) -------
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) sendEvent("tab_switch", "medium", 0);
  });

  // ------- Window blur / focus (minimize, alt-tab, app switch) -------
  let blurStart = null;
  window.addEventListener("blur", () => { blurStart = Date.now(); });
  window.addEventListener("focus", () => {
    if (blurStart) {
      const dur = (Date.now() - blurStart) / 1000;
      if (dur > 0.5) sendEvent("window_blur", "medium", dur);
      blurStart = null;
    }
  });

  // ------- Before unload -------
  window.addEventListener("beforeunload", (e) => {
    if (isInternalNavigation) return;
    sendEvent("page_reload_attempt", "high", 0);
    e.preventDefault();
    e.returnValue = "";
  });

  // ------- Copy / Paste / Right-click -------
  document.addEventListener("copy", () => sendEvent("copy_attempt", "low", 0));
  document.addEventListener("paste", () => sendEvent("paste_attempt", "low", 0));
  document.addEventListener("contextmenu", (e) => {
    e.preventDefault();
    sendEvent("right_click", "low", 0);
  });

  // ------- Heartbeat every 20s -------
  setInterval(() => {
    fetch(HEARTBEAT_URL, {
      method: "POST",
      headers: { "X-CSRFToken": getCSRF() },
    }).catch(() => {});
  }, 20000);

  // ==================== CAMERA + MULTI-FACE DETECTION ====================
  async function initCamera() {
    try {
      cameraStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      const video = document.getElementById("proctorVideo");
      if (video) { video.srcObject = cameraStream; await video.play(); }
      const st = document.getElementById("cameraStatus");
      if (st) { st.textContent = "Camera: ON"; st.className = "status-on"; }

      // Listen for camera interruption (student unplugs, another app grabs it)
      if (cameraStream) {
        cameraStream.getVideoTracks().forEach((track) => {
          track.addEventListener("ended", () => {
            sendEvent("camera_interrupted", "high", 0);
            const st2 = document.getElementById("cameraStatus");
            if (st2) { st2.textContent = "Camera: INTERRUPTED"; st2.className = "status-off"; }
          });
          track.addEventListener("mute", () => {
            sendEvent("camera_interrupted", "medium", 0);
          });
        });
      }

      startFaceDetection(video);
    } catch (err) {
      sendEvent("camera_denied", "medium", 0);
      const st = document.getElementById("cameraStatus");
      if (st) { st.textContent = "Camera: DENIED"; st.className = "status-off"; }
    }
  }

  async function startFaceDetection(videoEl) {
    try {
      const { FaceDetector, FilesetResolver } = await import(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.0/vision_bundle.mjs"
      );
      const vision = await FilesetResolver.forVisionTasks(
        "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.0/wasm"
      );
      const detector = await FaceDetector.createFromOptions(vision, {
        baseOptions: {
          modelAssetPath:
            "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/1/blaze_face_short_range.tflite",
          delegate: "GPU",
        },
        runningMode: "VIDEO",
        minDetectionConfidence: 0.5,
      });

      let lastTime = -1;
      let missingStreak = 0;
      let multiStreak = 0;          // consecutive ticks with >1 face
      let lastMultiCount = 0;
      const faceEl = document.getElementById("faceStatus");

      faceCheckInterval = setInterval(async () => {
        if (videoEl.readyState < 2) return;
        if (videoEl.currentTime === lastTime) return;
        lastTime = videoEl.currentTime;

        try {
          const result = detector.detectForVideo(videoEl, performance.now());
          const faces = result.detections || [];
          const count = faces.length;

          // Status pill
          if (faceEl) {
            if (count === 0) {
              faceEl.textContent = "Face: none";
              faceEl.className = "status-off";
            } else if (count === 1) {
              faceEl.textContent = "Face: 1 ✓";
              faceEl.className = "status-on";
            } else {
              faceEl.textContent = `Face: ${count} ⚠`;
              faceEl.className = "status-off";
            }
          }

          // Face missing: 3 consecutive seconds with zero faces
          if (count === 0) {
            missingStreak++;
            if (missingStreak === 3) {
              const d = await sendEvent("face_missing", "medium", 3);
              if (d && d.event_id) captureAndUpload(d.event_id);
            }
          } else {
            missingStreak = 0;
          }

          // Multiple faces: 2 consecutive seconds with >1 face → log
          // Use the max count seen during the streak for accurate reporting.
          if (count > 1) {
            multiStreak++;
            lastMultiCount = Math.max(lastMultiCount, count);
            if (multiStreak === 2) {
              const d = await sendEvent("multiple_faces", "high", 0, lastMultiCount);
              if (d && d.event_id) captureAndUpload(d.event_id);
            }
          } else {
            multiStreak = 0;
            lastMultiCount = 0;
          }
        } catch (e) {}
      }, 1000);
    } catch (e) {
      console.warn("Face detection init failed", e);
    }
  }

  function captureSnapshot() {
    return new Promise((resolve) => {
      const video = document.getElementById("proctorVideo");
      if (!video || !video.videoWidth) return resolve(null);
      const canvas = document.createElement("canvas");
      canvas.width = 320; canvas.height = 240;
      canvas.getContext("2d").drawImage(video, 0, 0, 320, 240);
      canvas.toBlob((blob) => resolve(blob), "image/jpeg", 0.7);
    });
  }

  async function captureAndUpload(eventId) {
    const blob = await captureSnapshot();
    if (!blob) return;
    try {
      const fd = new FormData();
      fd.append("snapshot", blob, "snap.jpg");
      await fetch(EVIDENCE_URL + eventId, {
        method: "POST",
        headers: { "X-CSRFToken": getCSRF() },
        body: fd,
      });
    } catch (e) {}
  }

  // ==================== AUTO-START CAMERA ====================
  (async function autoStart() {
    // Consent already captured on instructions page; re-acquire stream now.
    await initCamera();
  })();
})();