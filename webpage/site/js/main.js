(function(){
  var t=document.querySelector('.nav-toggle'),n=document.getElementById('site-nav');
  if(t&&n){t.addEventListener('click',function(){var o=n.classList.toggle('open');t.setAttribute('aria-expanded',o);});}
  var reduce=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  var c=navigator.connection||{};var save=c.saveData||/(^|-)2g$/.test(c.effectiveType||'');
  document.querySelectorAll('.media').forEach(function(fig){
    var v=fig.querySelector('video'),b=fig.querySelector('.vbtn');if(!v)return;
    function load(){v.querySelectorAll('source[data-src]').forEach(function(s){s.src=s.dataset.src;s.removeAttribute('data-src');});v.load();}
    function setBtn(){if(b){b.textContent=v.paused?'Play':'Pause';b.setAttribute('aria-label',v.paused?'Play animation':'Pause animation');}}
    if(b){b.hidden=false;v.removeAttribute('controls');
      b.addEventListener('click',function(){if(!v.querySelector('source').src){load();}if(v.paused){v.play();}else{v.pause();}});
      v.addEventListener('play',setBtn);v.addEventListener('pause',setBtn);}
    if(reduce||save){setBtn();if(b)b.textContent='Play';return;}
    if(!('IntersectionObserver' in window)){return;}
    var io=new IntersectionObserver(function(es){es.forEach(function(e){
      if(e.isIntersecting){if(!v.querySelector('source').src){load();}var p=v.play();if(p&&p.catch){p.catch(function(){});}}
      else{v.pause();}});},{threshold:0.25});
    io.observe(v);
  });
})();
