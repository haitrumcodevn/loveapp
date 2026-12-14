// Đồng hồ chạy trực tiếp: đã bên nhau bao nhiêu giờ, phút, giây
(function () {
  var el = document.getElementById("live");
  if (!el) return;
  var parts = el.dataset.start.split("-").map(Number);
  var start = new Date(parts[0], parts[1] - 1, parts[2]).getTime();
  function pad(n) { return String(n).padStart(2, "0"); }
  function tick() {
    var s = Math.max(0, Math.floor((Date.now() - start) / 1000));
    var h = Math.floor(s / 3600);
    el.textContent = "Tức là " + h.toLocaleString("vi-VN") + " giờ " +
      pad(Math.floor((s % 3600) / 60)) + " phút " + pad(s % 60) + " giây";
  }
  tick();
  setInterval(tick, 1000);
})();

// Xem ảnh phóng to
(function () {
  var dlg = document.getElementById("viewer");
  if (!dlg || !dlg.showModal) return;
  var img = document.getElementById("viewer-img");
  var cap = document.getElementById("viewer-cap");
  document.querySelectorAll(".shot").forEach(function (btn) {
    btn.addEventListener("click", function () {
      img.src = btn.dataset.src;
      img.alt = btn.dataset.cap || "Ảnh của hai bạn";
      cap.textContent = btn.dataset.cap || "";
      dlg.showModal();
    });
  });
  dlg.addEventListener("click", function (e) { if (e.target === dlg) dlg.close(); });
})();

// Hỏi lại trước khi xoá
document.querySelectorAll("form[data-confirm]").forEach(function (f) {
  f.addEventListener("submit", function (e) {
    if (!window.confirm(f.dataset.confirm)) e.preventDefault();
  });
});

// Những trò chơi nhỏ dành cho hai người
(function () {
  var questions = [
    "Khoảnh khắc nào bên nhau khiến bạn nhớ nhất?",
    "Nếu được đi du lịch ngay ngày mai, hai bạn sẽ đi đâu?",
    "Món ăn nào bạn muốn cùng người ấy thử?",
    "Điều nhỏ bé nào người ấy làm khiến bạn thấy được yêu thương?",
    "Nếu viết một lời cảm ơn hôm nay, bạn sẽ viết gì?",
    "Buổi hẹn lý tưởng của hai bạn sẽ diễn ra thế nào?",
    "Có điều gì bạn muốn cùng người ấy học trong năm nay?"
  ];
  var dates = ["Cùng nấu một món mới", "Đi dạo và chụp ảnh", "Xem một bộ phim yêu thích", "Mua đồ ăn vặt rồi picnic", "Cùng nghe nhạc và kể chuyện", "Thử một quán cà phê mới", "Cùng ngắm hoàng hôn", "Chơi trò chơi board game", "Tự làm một món quà nhỏ", "Đi ăn món người ấy thích"];
  var challenges = ["Ôm người ấy ít nhất 20 giây.", "Nói 3 điều bạn trân trọng ở người ấy.", "Chụp một tấm ảnh thật tự nhiên cùng nhau.", "Nhắn một tin yêu thương bất ngờ.", "Cùng tạo một playlist 5 bài hát.", "Nhắc lại lần đầu hai bạn gặp nhau.", "Dành 10 phút chỉ để lắng nghe nhau."];
  function choose(list) { return list[Math.floor(Math.random() * list.length)]; }
  var q = document.getElementById("daily-question");
  var d = document.getElementById("date-result");
  var c = document.getElementById("challenge-result");
  var qb = document.getElementById("next-question");
  var db = document.getElementById("spin-date");
  var cb = document.getElementById("next-challenge");
  if (qb && q) qb.addEventListener("click", function () { q.textContent = choose(questions); });
  if (db && d) db.addEventListener("click", function () {
    db.disabled = true; d.classList.add("spinning");
    var ticks = 0; var timer = setInterval(function () {
      d.textContent = choose(dates); ticks++;
      if (ticks >= 12) { clearInterval(timer); db.disabled = false; d.classList.remove("spinning"); }
    }, 100);
  });
  if (cb && c) cb.addEventListener("click", function () { c.textContent = choose(challenges); });
})();


// Mở hộp quà bí mật
(function () {
  var button = document.getElementById("open-gift");
  var message = document.getElementById("gift-message");
  if (!button || !message) return;
  button.addEventListener("click", function () {
    var opened = button.getAttribute("aria-expanded") === "true";
    button.setAttribute("aria-expanded", String(!opened));
    message.hidden = opened;
    button.classList.toggle("opened", !opened);
    button.querySelector(".gift-emoji").textContent = opened ? "🎁" : "💝";
    button.querySelector(".gift-hint").textContent = opened ? "Chạm để mở quà" : "Món quà đã được mở ♡";
    if (!opened) message.scrollIntoView({ behavior: "smooth", block: "center" });
  });
})();

// Trái tim bay nhẹ, tôn trọng cài đặt giảm chuyển động
(function () {
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  document.addEventListener("click", function (event) {
    var target = event.target.closest("button, a");
    if (!target || target.closest("form")) return;
    var heart = document.createElement("span");
    heart.className = "click-heart"; heart.textContent = "♥";
    heart.style.left = event.clientX + "px"; heart.style.top = event.clientY + "px";
    document.body.appendChild(heart); window.setTimeout(function () { heart.remove(); }, 950);
  });
})();
