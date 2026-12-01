// 도안사랑교회 홈페이지 스크립트: 모바일 메뉴, 앨범 사진 크게 보기
(function () {
  var body = document.body;

  // 모바일 메뉴 열고 닫기
  var openBtn = document.querySelector('.m-menu-btn');
  var closeBtn = document.querySelector('.m-close');
  var dim = document.querySelector('.m-dim');
  function setMenu(open) { body.classList.toggle('menu-open', open); if (openBtn) openBtn.setAttribute('aria-expanded', open ? 'true' : 'false'); }
  if (openBtn) openBtn.addEventListener('click', function () { setMenu(true); });
  if (closeBtn) closeBtn.addEventListener('click', function () { setMenu(false); });
  if (dim) dim.addEventListener('click', function () { setMenu(false); });
  document.querySelectorAll('.m-toggle').forEach(function (btn) {
    btn.addEventListener('click', function () { btn.parentElement.classList.toggle('open'); });
  });

  // 대문 슬라이드 (빨간 화면과 교회 사진)
  var hero = document.querySelector('.hero.has-slides');
  if (hero) {
    var slides = hero.querySelectorAll('.hero-slide');
    var dots = hero.querySelectorAll('.hero-dot');
    var cur = 0, timer = null, held = false, INTERVAL = 7000;
    var left = INTERVAL, since = 0;
    hero.style.setProperty('--hero-interval', INTERVAL / 1000 + 's');
    var go = function (n) {
      cur = (n + slides.length) % slides.length;
      for (var k = 0; k < slides.length; k++) {
        slides[k].classList.toggle('is-active', k === cur);
        if (dots[k]) { dots[k].classList.toggle('is-active', k === cur); dots[k].setAttribute('aria-pressed', k === cur ? 'true' : 'false'); }
      }
      hero.classList.toggle('on-photo', cur > 0);
      left = INTERVAL;
      if (dots[cur]) { var s = dots[cur].firstChild; s.style.animation = 'none'; void s.offsetWidth; s.style.animation = ''; }
    };
    // 막대가 차오르는 것과 넘어가는 시점을 하나의 시계로 맞춘다. 멈추면 막대도 그 자리에 멈추고, 다시 가면 남은 만큼만 이어서 찬다
    var play = function () {
      if (timer || held || document.hidden) return;
      hero.classList.add('is-playing');
      hero.classList.remove('is-paused');
      since = Date.now();
      timer = setTimeout(function () { timer = null; go(cur + 1); play(); }, left);
    };
    var pause = function () {
      if (timer) { clearTimeout(timer); timer = null; left = Math.max(0, left - (Date.now() - since)); }
      hero.classList.add('is-paused');
    };
    var jump = function (n) { var was = !!timer; pause(); go(n); if (was || !held) play(); };
    Array.prototype.forEach.call(dots, function (d, k) {
      d.addEventListener('click', function () { jump(k); });
    });
    // 아래쪽 막대와 버튼 위에 마우스를 올리거나, 키보드로 그 안에 머물 때만 잠시 멈춘다
    var bar = hero.querySelector('.hero-dots-wrap');
    var hold = function (on) { held = on; if (on) pause(); else play(); };
    if (bar) {
      bar.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') hold(true); });
      bar.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hold(false); });
    }
    hero.addEventListener('focusin', function (e) { if (e.target.matches && e.target.matches(':focus-visible')) hold(true); });
    hero.addEventListener('focusout', function () { if (held && !(bar && bar.matches(':hover'))) hold(false); });
    document.addEventListener('visibilitychange', function () { if (document.hidden) pause(); else play(); });
    var x0 = null;
    hero.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
    hero.addEventListener('touchend', function (e) {
      if (x0 === null) return;
      var dx = e.changedTouches[0].clientX - x0; x0 = null;
      if (Math.abs(dx) > 50) jump(cur + (dx < 0 ? 1 : -1));
    }, { passive: true });
    go(0); play();
  }

  // 대문 행사: 행사 날이 지나면 숨기고, 남은 날을 표시 (한국 시간 기준)
  var today = new Date().toLocaleDateString('en-CA', { timeZone: 'Asia/Seoul' });
  Array.prototype.forEach.call(document.querySelectorAll('.event[data-date]'), function (ev) {
    var d = ev.getAttribute('data-date');
    if (d < today) { ev.parentNode.removeChild(ev); return; }
    var left = Math.round((Date.parse(d) - Date.parse(today)) / 864e5);
    var tag = ev.querySelector('.event-dday');
    if (tag && left <= 30) { tag.textContent = left === 0 ? '오늘' : 'D-' + left; tag.hidden = false; }
  });

  // 사진 크게 보기 (앨범 사진, 행사 포스터)
  var photos = Array.prototype.slice.call(document.querySelectorAll('.photos .photo'));
  var zooms = Array.prototype.slice.call(document.querySelectorAll('.js-zoom'));
  if (!photos.length && zooms.length) photos = [zooms[0]];
  if (!photos.length) return;
  var idx = 0;
  var box = document.createElement('div');
  box.className = 'lightbox';
  box.hidden = true;
  box.innerHTML = '<span class="lb-count"></span><img alt=""><button class="lb-prev" aria-label="이전 사진">&#8249;</button>' +
    '<button class="lb-next" aria-label="다음 사진">&#8250;</button><button class="lb-close" aria-label="닫기">&times;</button>';
  body.appendChild(box);
  var img = box.querySelector('img');
  var count = box.querySelector('.lb-count');

  function show(i) {
    idx = (i + photos.length) % photos.length;
    img.src = photos[idx].getAttribute('href');
    count.textContent = (idx + 1) + ' / ' + photos.length;
    box.hidden = false;
    box.style.display = '';
  }
  function hide() { box.hidden = true; box.style.display = 'none'; }
  hide();

  photos.forEach(function (a, i) {
    a.addEventListener('click', function (e) { e.preventDefault(); show(i); });
  });
  zooms.forEach(function (a) {
    if (photos.indexOf(a) < 0) a.addEventListener('click', function (e) { e.preventDefault(); show(0); });
  });
  if (photos.length < 2) {
    box.querySelector('.lb-prev').style.display = 'none';
    box.querySelector('.lb-next').style.display = 'none';
    count.style.display = 'none';
  }
  box.querySelector('.lb-prev').addEventListener('click', function (e) { e.stopPropagation(); show(idx - 1); });
  box.querySelector('.lb-next').addEventListener('click', function (e) { e.stopPropagation(); show(idx + 1); });
  box.querySelector('.lb-close').addEventListener('click', hide);
  box.addEventListener('click', function (e) { if (e.target === box) hide(); });
  document.addEventListener('keydown', function (e) {
    if (box.hidden) return;
    if (e.key === 'Escape') hide();
    if (e.key === 'ArrowLeft') show(idx - 1);
    if (e.key === 'ArrowRight') show(idx + 1);
  });

  // 손가락으로 넘기기
  var startX = null;
  box.addEventListener('touchstart', function (e) { startX = e.touches[0].clientX; }, { passive: true });
  box.addEventListener('touchend', function (e) {
    if (startX === null) return;
    var dx = e.changedTouches[0].clientX - startX;
    if (Math.abs(dx) > 50) show(idx + (dx < 0 ? 1 : -1));
    startX = null;
  });
})();
