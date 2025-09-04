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



/*===== smtpjs backend =====*/


function evalidate(){

    let name = document.getElementById("Name").value;
    let email = document.getElementById("Email").value;
    let contact = document.getElementById("Phn").value;     
    let message = document.getElementById("Msg").value;

    if( name=="" && email=="" && contact=="" ){
        alert("Please fill out your name, email and contact");
        return false;
    }else{
        sendemail();
    }

}


                
function sendemail(){

    let name = document.getElementById("Name").value;
    let email = document.getElementById("Email").value;
    let contact = document.getElementById("Phn").value;
    let message = document.getElementById("Msg").value;
    
    
    let ebody = "Name:" + name + "<br/> Email:" + email + "<br/> Contact Number:" + contact + "<br/> Message:" + message;
    
    
    Email.send({
        SecureToken : "90273ad9-8688-48e8-b091-4e6bb5f3d9e9", 
        To : 'nutrivisorapp@gmail.com', 
        From : "nutrivisorapp@gmail.com",
        Subject : "Contact_Form" ,
        Body : ebody
    }).then(
      message => alert("The Form Was Successfully Submitted......")

    );
    document.getElementById("myForm").reset()
    }
