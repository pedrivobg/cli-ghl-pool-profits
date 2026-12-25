window.__fixModal=()=>{
 const body=document.querySelector('.crm-opportunities-modal-body');if(!body)return 'nomodal';
 for(const c of body.children){if(c.querySelector('.wrapperHeader')||/Created by/.test(c.innerText||'')&&c.getBoundingClientRect().width<240&&!c.querySelector('#opportunitiesForm'))c.style.display='none';}
 const modal=body.closest('.hr-modal, [role=dialog]')||document;
 const leaf=t=>[...modal.querySelectorAll('*')].filter(x=>x.children.length<=2&&(x.innerText||'').trim()===t);
 for(const e of leaf('Manage fields')){let x=e;while(x.parentElement&&x.parentElement.getBoundingClientRect().width<150)x=x.parentElement;x.style.display='none'}
 for(const e of [...modal.querySelectorAll('*')].filter(x=>/^Created by/.test((x.innerText||'').trim())&&x.getBoundingClientRect().width<140)){e.style.display='none'}
 const upd=[...modal.querySelectorAll('button')].find(b=>/^\s*Update\s*$/.test(b.innerText));
 if(upd){const f=upd.parentElement;f.style.gap='8px';f.style.justifyContent='flex-end';for(const b of f.querySelectorAll('button'))if(!b.innerText.trim())b.style.display='none';}
 return 'ok';};
