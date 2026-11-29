/* Filter navigation shortcuts only; never modify product records or forms. */
(() => {
 const root=document.querySelector('.pro-dashboard[data-merchant228]');
 if(!root)return;
 const search=root.querySelector('[data-search528]'), grid=root.querySelector('[data-grid528]');
 if(!search||!grid)return;
 const normalize=value=>String(value).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
 search.addEventListener('input',()=>{
  const query=normalize(search.value);
  let count=0;
  grid.querySelectorAll('.nu528-card').forEach(card=>{
   card.hidden=!normalize(card.textContent).includes(query);
   if(!card.hidden)count++;
  });
  const empty=root.querySelector('[data-empty528]');
  if(empty)empty.hidden=count!==0;
 });
})();
