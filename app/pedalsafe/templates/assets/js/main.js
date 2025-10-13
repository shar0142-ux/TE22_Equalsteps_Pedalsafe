/*===== MENU SHOW Y HIDDEN =====*/
const navMenu = document.getElementById('nav-menu'),
    toggleMenu = document.getElementById('nav-toggle'),
    closeMenu = document.getElementById('nav-close')

// SHOW
toggleMenu.addEventListener('click', ()=>{
    navMenu.classList.toggle('show')
})

// HIDDEN
closeMenu.addEventListener('click', ()=>{
    navMenu.classList.remove('show')
})

/*===== MOUSEMOVE HOME IMG =====*/
document.addEventListener('mousemove', move);
function move(e){
    this.querySelectorAll('.move').forEach(layer =>{
        const speed = layer.getAttribute('data-speed')

        const x = (window.innerWidth - e.pageX*speed)/120
        const y = (window.innerHeight - e.pageY*speed)/120

        layer.style.transform = `translateX(${x}px) translateY(${y}px)`
    })
}

/*===== GSAP ANIMATION =====*/
// NAV
gsap.from('.nav__logo, .nav__toggle', {opacity: 0, duration: 1, delay:2, y: 10})
gsap.from('.nav__item', {opacity: 0, duration: 1, delay: 2.1, y: 30, stagger: 0.2,})

// HOME
gsap.from('.home__title', {opacity: 0, duration: 1, delay:1.6, y: 30})
gsap.from('.home__description', {opacity: 0, duration: 1, delay:1.8, y: 30})
gsap.from('.home__button', {opacity: 0, duration: 1, delay:2.1, y: 30})
gsap.from('.home__img', {opacity: 0, duration: 1, delay:1.3, y: 30})


// Smooth-scroll to section when landing with a hash (e.g. /#features)
  (function() {
    function smoothToHash() {
      var h = location.hash;
      if (!h) return;
      var $t = $(h);
      if (!$t.length && h === '#features') {
        // fallback to the data-scroll-index you use for Features
        $t = $('[data-scroll-index="1"]');
      }
      if ($t.length) {
        $('html,body').stop().animate(
          { scrollTop: $t.offset().top - 80 }, // match your topOffset
          600                                   // match your scrollTime
        );
      }
    }

    // On first load
    $(smoothToHash);

    // If you navigate within the home page and hashes change
    $(window).on('hashchange', smoothToHash);
  })();
</script>