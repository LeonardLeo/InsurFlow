"use strict";
document.getElementById("login-form").addEventListener("submit",async e=>{
 e.preventDefault();const form=e.currentTarget,b=form.querySelector("button"),status=document.getElementById("login-status");
 b.disabled=true;status.textContent="Signing in…";
 try{const r=await fetch("/api/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(Object.fromEntries(new FormData(form)))});const d=await r.json();if(!r.ok)throw Error(d.error);location.replace("/");}
 catch(err){status.textContent=err.message;form.elements.password.value="";b.disabled=false;}
});