"use strict";
(function(){
const root=document.getElementById("catalog");if(!root)return;
const cards=Array.from(root.querySelectorAll("[data-id]"));const quantities=new Map();
const money=cents=>new Intl.NumberFormat("pt-BR",{style:"currency",currency:"BRL"}).format(cents/100);
const send=document.getElementById("send"),notice=document.getElementById("notice");
function selected(){return cards.filter(c=>(quantities.get(c.dataset.id)||0)>0);}
function totals(){return selected().reduce((a,c)=>{const q=quantities.get(c.dataset.id);return [a[0]+q,a[1]+q*Number(c.dataset.price)];},[0,0]);}
function refresh(){const [count,total]=totals();document.getElementById("count").textContent=count+" "+(count===1?"item":"itens");document.getElementById("total").textContent=money(total);send.disabled=!count||!/^55[0-9]{10,11}$/.test(root.dataset.phone);}
cards.forEach(card=>{const output=card.querySelector("output"),note=card.querySelector(".nu-note");card.querySelectorAll("[data-step]").forEach(button=>button.addEventListener("click",()=>{const q=Math.max(0,Math.min(Number(card.dataset.max),(quantities.get(card.dataset.id)||0)+Number(button.dataset.step)));quantities.set(card.dataset.id,q);output.textContent=q;note.hidden=!q;refresh();}));});
const categories=Array.from(root.querySelectorAll("[data-category][aria-pressed]"));categories.forEach(button=>button.addEventListener("click",()=>{categories.forEach(b=>b.setAttribute("aria-pressed",String(b===button)));cards.forEach(c=>c.hidden=!!button.dataset.category&&c.dataset.category!==button.dataset.category);}));
send.addEventListener("click",()=>{const [count,total]=totals();const phone=root.dataset.phone;if(!count||!/^55[0-9]{10,11}$/.test(phone))return;const lines=["Olá, "+root.dataset.store+"! Gostaria de consultar este pedido pelo NowUp:"];selected().forEach(c=>{const q=quantities.get(c.dataset.id);lines.push(q+"x "+c.dataset.name+" — "+money(q*Number(c.dataset.price)));const note=c.querySelector("textarea").value.trim();if(note)lines.push("Observação: "+note);});const general=document.getElementById("general").value.trim();if(general)lines.push("Observações gerais: "+general);lines.push("Total estimado: "+money(total),"Podem confirmar a disponibilidade e o valor final?");location.assign("https://wa.me/"+phone+"?text="+encodeURIComponent(lines.join("\n")));});
document.getElementById("share").addEventListener("click",async()=>{try{const url=location.origin+location.pathname;if(navigator.share){await navigator.share({title:root.dataset.store,url});}else if(navigator.clipboard){await navigator.clipboard.writeText(url);notice.textContent="Link copiado.";}else{notice.textContent=url;}}catch(e){if(e.name!=="AbortError")notice.textContent=location.origin+location.pathname;}});
refresh();
})();