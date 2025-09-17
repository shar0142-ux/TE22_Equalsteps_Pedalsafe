var swiper = new Swiper(".mySwiper", {
      effect: "coverflow",
      grabCursor: true,
      centeredSlides: true,
      slidesPerView: "auto",
      loop: false,
      initialSlide: 0,
      autoplay: {
        delay: 6000,
        disableOnInteraction: false,
        stopOnLastSlide: true,
      },
      coverflowEffect: {
        rotate: 15,
        stretch: 0,
        depth: 200,
        modifier: 1,
        slideShadows: true,
      },
      pagination: {
        el: ".swiper-pagination",
        clickable: true,
        dynamicBullets: true,
      },
      // keyboard control
      keyboard: {
        enabled: true,
        onlyInViewport: true,
      },
      // mousewheel control
      mousewheel: {
        invert: false,
      },
      // mouse hover control
      on: {
        init: function () {
          // ensure the first slide starts (Ao Shen)
          this.slideTo(0, 0);
          const swiperEl = this.el;
          let isHovering = false;
          let mouseX = 0;
          let centerX = 0;
          
          // mouse enter to pause autoplay
          swiperEl.addEventListener('mouseenter', () => {
            isHovering = true;
            this.autoplay.stop();
          });
          
          // mouse leave to resume autoplay
          swiperEl.addEventListener('mouseleave', () => {
            isHovering = false;
            this.autoplay.start();
          });
          
          // mouse move to control slide (with debounce)
          let lastSlideTime = 0;
          const slideDelay = 1200; // 1200ms debounce delay, reduce sensitivity
          
          swiperEl.addEventListener('mousemove', (e) => {
            if (!isHovering) return;
            
            const now = Date.now();
            if (now - lastSlideTime < slideDelay) return;
            
            const rect = swiperEl.getBoundingClientRect();
            centerX = rect.left + rect.width / 2;
            mouseX = e.clientX;
            
            // based on mouse position to decide slide direction, increase trigger area
            if (mouseX < centerX - 150) {
              // mouse on the left, slide backward (Ao Shen → Surya → Chunyu → William)
              if (!this.isEnd) {
                this.slideNext();
                lastSlideTime = now;
              }
            } else if (mouseX > centerX + 150) {
              // mouse on the right, slide forward (William → Chunyu → Surya → Ao Shen)
              if (!this.isBeginning) {
                this.slidePrev();
                lastSlideTime = now;
              }
            }
          });
          
          // add touch gesture support
          let startX = 0;
          let startY = 0;
          
          swiperEl.addEventListener('touchstart', (e) => {
            startX = e.touches[0].clientX;
            startY = e.touches[0].clientY;
          });
          
          swiperEl.addEventListener('touchend', (e) => {
            if (!startX || !startY) return;
            
            const endX = e.changedTouches[0].clientX;
            const endY = e.changedTouches[0].clientY;
            
            const diffX = startX - endX;
            const diffY = startY - endY;
            
            // ensure it's a horizontal slide instead of a vertical slide
            if (Math.abs(diffX) > Math.abs(diffY)) {
              if (Math.abs(diffX) > 50) { // minimum slide distance
                if (diffX > 0) {
                  // slide left, show next (Ao Shen → Surya → Chunyu → William)
                  if (!this.isEnd) {
                    this.slideNext();
                  }
                } else {
                  // slide right, show previous (William → Chunyu → Surya → Ao Shen)
                  if (!this.isBeginning) {
                    this.slidePrev();
                  }
                }
              }
            }
            
            startX = 0;
            startY = 0;
          });
        }
      }
    });
    
    // ensure the first slide is displayed after page load
    document.addEventListener('DOMContentLoaded', function() {
      setTimeout(function() {
        if (swiper) {
          swiper.slideTo(0, 0);
        }
      }, 100);
    });
