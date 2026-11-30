(function(){
  var css=document.createElement('style');
  css.textContent='#demo-modal{position:fixed;inset:0;z-index:1000;display:none;align-items:center;justify-content:center;background:rgba(3,4,3,.88);backdrop-filter:blur(10px)}#demo-modal.open{display:flex}#demo-modal video{width:min(92vw,calc(86vh*16/9));aspect-ratio:16/9;background:#050505;border:1px solid #9bb88255;border-radius:6px;box-shadow:0 30px 90px #000a}#demo-modal .close{position:absolute;top:22px;right:26px;width:44px;height:44px;border:1px solid #9bb88288;border-radius:3px;background:#090b09;color:#eef4ea;font-size:22px;cursor:pointer}#demo-modal .close:hover,#demo-modal .dl:hover{color:#c8f8a3;border-color:#c8f8a3}#demo-modal .dl{position:absolute;top:22px;right:82px;height:44px;display:flex;align-items:center;gap:8px;padding:0 16px;border:1px solid #9bb88288;border-radius:3px;background:#090b09;color:#eef4ea;font:600 15px Arimo,sans-serif;text-decoration:none}';
  document.head.appendChild(css);
  var m=document.createElement('div');m.id='demo-modal';m.setAttribute('role','dialog');m.setAttribute('aria-label','Demo video');
  m.innerHTML='<a class="dl" href="demo_video/ropedia_xhand_bench_demo.mp4" download="Ropedia_X_Hand_Bench_demo.mp4" aria-label="Download video"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12M6 11l6 6 6-6M4 21h16"/></svg>Download</a><button class="close" type="button" aria-label="Close">&times;</button><video controls playsinline preload="none"></video>';
  document.body.appendChild(m);
  var v=m.querySelector('video');
  function close(){m.classList.remove('open');v.pause();}
  m.querySelector('.close').onclick=close;
  m.addEventListener('click',function(e){if(e.target===m)close();});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&m.classList.contains('open'))close();});
  var b=document.getElementById('release-video');
  if(b)b.addEventListener('click',function(){if(!v.src)v.src='demo_video/ropedia_xhand_bench_demo.mp4';m.classList.add('open');v.play().catch(function(){});});
})();
