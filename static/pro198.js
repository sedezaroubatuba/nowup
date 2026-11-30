/* V198 merchant navigation: restored missing asset. */
(() => {
 'use strict';
 function init(){
  const root=document.querySelector('.pro-dashboard');if(!root||root.dataset.nav198==='ready')return;
  const main=root.querySelector('main');if(!main)return;
  const sections=Array.from(main.children).filter(e=>e.tagName==='SECTION'&&e.id);
  function close(){
   root.classList.remove('nu198-menu-open','pro-menu-open');
   root.querySelector('[data-pro-menu-toggle]')?.setAttribute('aria-expanded','false');
   const shade=root.querySelector('.v60-shade');if(shade)shade.hidden=true;
  }
  function navigate(hash,scroll=true){
   let key;try{key=decodeURIComponent((hash||(root.hasAttribute('data-merchant228')?'#pedidos-ativos':'#inicio')).slice(1));}catch(_){return false;}
   key=key||'inicio';if(key==='hoje')key='pedidos-ativos';if(key==='pratos')key='cardapio';if(key==='configuracoes')key='perfil';
   let target=document.getElementById(key);
   if(!target&&['produtos-loja','novo-produto','categorias-loja','acompanhamentos-combos','bairros-entrega265','entrega-pagamento','exibicao-produtos'].includes(key))target=document.getElementById('cardapio');
   if(!target||!main.contains(target))return false;
   const parent=sections.find(s=>s===target||s.contains(target));if(!parent)return false;
   const groups={inicio:['inicio','pedidos-ativos'],resumo:['resumo','estatisticas'],relatorios:['relatorios','mais-pedidos'],perfil:['perfil']};
   const visibleIds=groups[key]||[parent.id];
   sections.forEach(s=>{const visible=visibleIds.includes(s.id);if(s.dataset.visible198===String(visible))return;s.dataset.visible198=String(visible);s.hidden=!visible;s.style.setProperty('display',visible?(s.id==='estatisticas'?'grid':'block'):'none','important');});
   for(let e=target;e&&e!==main;e=e.parentElement)if(e.tagName==='DETAILS')e.open=true;
   document.querySelectorAll('a[data-nav198],.pro-sidebar a[href^="#"]').forEach(a=>{const active=a.hash==='#'+key||(a.hash==='#produtos-loja'&&parent.id==='cardapio')||(a.hash==='#perfil'&&parent.id==='perfil')||(a.hash==='#produtos-peso370'&&parent.id==='peso-loja')||(a.hash==='#adicionais'&&parent.id==='adicionais');if(active)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
   // Keep the real forms and legacy URLs; display only the selected subsection.
   root.querySelectorAll('[data-hide528]').forEach(e=>e.removeAttribute('data-hide528'));
   const catalog=document.getElementById('cardapio');
   const content=catalog?.querySelector('[data-catalog-content528]');
   if(content && parent===catalog){
    if(key==='cardapio' && catalog.querySelector('[data-grid528]')) content.setAttribute('data-hide528','');
    else if(content.contains(target)){
     Array.from(content.children).forEach(e=>{
      if(!e.contains(target) && !e.matches('script,link,style,[data-catalog-back528]')) e.setAttribute('data-hide528','');
     });
    }
   }
   const configKeys=['horarios','entrega-pagamento','bairros-entrega265','avisos-aparelho','aviso-carrinho'];
   const visualKeys=['identidade','exibicao-produtos','publicidade'];
   const profileBack=document.querySelector('[data-profile-back528]');
   if(profileBack)profileBack.hidden=true;
   if(parent.id==='perfil' && key==='perfil'){
    const groups=parent.querySelector('.nu-store-config-groups');
    if(groups){
     Array.from(groups.children).forEach(e=>{
      if(!e.querySelector('#plano,#cardapio-independente'))e.setAttribute('data-hide528','');
     });
    }
    parent.querySelector('.merchant-shortcuts')?.setAttribute('data-hide528','');
   }
   if(parent.id==='perfil' && [...configKeys,...visualKeys,'plano','cardapio-independente'].includes(key)){
    const groups=parent.querySelector('.nu-store-config-groups');
    if(groups?.contains(target)){
     Array.from(parent.children).forEach(e=>{if(e!==groups&&!e.matches('script,link,style,[data-profile-back528]'))e.setAttribute('data-hide528','');});
     Array.from(groups.children).forEach(e=>{if(!e.contains(target)&&!e.matches('script,link,style'))e.setAttribute('data-hide528','');});
     if(profileBack){
      profileBack.hidden=false;
      profileBack.href=configKeys.includes(key)?'#ajustes-loja':visualKeys.includes(key)?'#personalizacao-loja':'#perfil';
      profileBack.textContent='‹ Voltar';
     }
    }
   }
   // Highlight parent destinations while browsing their forms.
   const activeSection=parent.id==='cardapio'||['peso-loja','adicionais','combos-loja','lanches-refeicoes322','rascunhos-offline'].includes(parent.id)?'cardapio':
    configKeys.includes(key)?'ajustes-loja':visualKeys.includes(key)?'personalizacao-loja':parent.id;
   root.querySelectorAll('.pro-sidebar a[href^="#"]').forEach(a=>{
    if(a.hash==='#'+activeSection || a.hash==='#'+key)a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
   });
   root.classList.add('show-full-dashboard');
   close();if(scroll)requestAnimationFrame(()=>target.scrollIntoView({block:'start',behavior:'auto'}));
   return true;
  }
  window.addEventListener('click',event=>{
   if(event.defaultPrevented||event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
   const node=event.target.closest?.('a,button');if(!node)return;
   if(root.contains(node)&&node.matches('[data-pro-menu-toggle]')){
    event.preventDefault();event.stopImmediatePropagation();
    const open=!root.classList.contains('nu198-menu-open');close();root.classList.toggle('nu198-menu-open',open);
    node.setAttribute('aria-expanded',String(open));const shade=root.querySelector('.v60-shade');if(shade)shade.hidden=!open;return;
   }
   if(root.contains(node)&&node.matches('[data-close-pro-menu]')){event.preventDefault();event.stopImmediatePropagation();close();return;}
   if(node.matches('[data-panel-back-top]')){event.preventDefault();event.stopImmediatePropagation();window.scrollTo({top:0,behavior:'smooth'});return;}
   if(node.tagName==='A'&&(root.contains(node)||node.closest('.nu198-bottom,.nu457-merchant-bottom'))){
    const href=node.getAttribute('href')||'',url=new URL(node.href,location.href);
    const onlyFeedback=[...new URLSearchParams(location.search).keys()].every(key=>['ok','erro'].includes(key));
    const local=href.startsWith('#')||(url.origin===location.origin&&url.pathname===location.pathname&&url.hash&&(url.search===location.search||(!url.search&&onlyFeedback)));
    if(node.target&&node.target!=='_self'||node.hasAttribute('download'))return;
    if(local&&navigate(url.hash)){event.preventDefault();event.stopImmediatePropagation();const destination=(href.startsWith('#')?location.pathname+location.search:url.pathname+url.search)+url.hash;if(location.pathname+location.search+location.hash!==destination)history.pushState(null,'',destination);window.dispatchEvent(new Event('nowup:merchant-tab528'));}
   }
  },true);
  window.addEventListener('hashchange',()=>navigate(location.hash));
  window.addEventListener('popstate',()=>navigate(location.hash));
  window.addEventListener('nowup:panelnavigate',()=>navigate(location.hash));
  window.addEventListener('keydown',event=>{if(event.key==='Escape')close();});
  root.dataset.nav198='ready';
  if(!navigate(location.hash||(root.hasAttribute('data-merchant228')?'#pedidos-ativos':'#inicio'),false))navigate('#inicio',false);
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);else init();
})();

