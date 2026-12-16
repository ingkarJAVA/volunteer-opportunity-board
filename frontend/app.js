// Student 4: API integration, session restoration, and UI states.
'use strict';
const $ = selector => document.querySelector(selector);
const state = { user: null, opportunities: [], applications: [], offset: 0, pageSize: 12, more: false, authMode: 'login', filters: {category:'',location:'',keyword:''}, listVersion: 0, dashboardVersion: 0, detailVersion: 0, listLoading: false, sessionVersion: 0 };
const escapeText = text => String(text ?? '');
function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  Object.entries(props).forEach(([key, value]) => {
    if (key === 'className') node.className = value;
    else if (key === 'text') node.textContent = escapeText(value);
    else if (key === 'dataset') Object.entries(value).forEach(([k,v]) => node.dataset[k] = v);
    else node.setAttribute(key, String(value));
  });
  children.forEach(child => node.append(child));
  return node;
}
const makeButton = (label, action, kind = '') => el('button', {type:'button',className:`link-button ${kind}`,text:label,dataset:{action}});
function notify(message, isError = false) { const toast=$('#toast'); toast.textContent=message;toast.classList.toggle('error',isError);toast.classList.remove('hidden'); clearTimeout(notify.timer);notify.timer=setTimeout(()=>toast.classList.add('hidden'),4200); }
function showStatus(id, message) { $(id).textContent=message; }
const request = API.request;
function openDialog(dialog){if(!dialog.open)dialog.showModal();}
function closeDialog(dialog){if(dialog.open)dialog.close();}
function loginUI(){const logged=Boolean(state.user);$('#open-auth').classList.toggle('hidden',logged);$('#logout').classList.toggle('hidden',!logged);$('#user-label').classList.toggle('hidden',!logged);$('#user-label').textContent=logged?state.user.username+' · '+state.user.role:'';document.querySelector('[data-nav="dashboard"]').classList.toggle('hidden',!logged);$('#dashboard').classList.toggle('hidden',!logged);$('#new-opportunity').classList.toggle('hidden',!logged || state.user.role!=='organizer');if(logged) $('#dashboard-intro').textContent=state.user.role==='organizer'?'Create opportunities and review applications.':'Track your volunteering applications and their progress.';}
function logout(message=true) {
  API.setToken(null);
  state.sessionVersion++;
  state.dashboardVersion++;
  state.detailVersion++;
  state.user=null;
  state.applications=[];
  closeDialog($('#details-dialog'));
  closeDialog($('#editor-dialog'));
  loginUI();
  $('#dashboard-content').replaceChildren();
  showStatus('#dashboard-status','');
  $('#retry-dashboard').classList.add('hidden');
  if(message) notify('You have logged out.');
  if(location.hash==='#dashboard') location.hash='#discover';
}
window.addEventListener('voluntr:session-expired',()=>{
  logout(false);
  notify('Your session expired. Please log in again.',true);
});
async function restoreSession() {
  if(!API.hasToken()) return;
  $('#open-auth').disabled=true;
  try {
    state.user=await request('/auth/me');
    loginUI();
    await loadDashboard();
  } catch(error) {
    if(error.status!==401) {
      logout(false);
      notify('Could not restore your session. Please log in again.',true);
    }
  } finally { $('#open-auth').disabled=false; }
}
function setAuthMode(mode){state.authMode=mode;const register=mode==='register';$('#register-fields').classList.toggle('hidden',!register);$('#auth-title').textContent=register?'Join the community':'Log in to continue';$('#auth-submit').textContent=register?'Create account':'Log in';$('#auth-password').minLength=register?8:1;$('#auth-password').autocomplete=register?'new-password':'current-password';$('#auth-name').required=register;$('#tab-login').classList.toggle('active',!register);$('#tab-register').classList.toggle('active',register);$('#tab-login').setAttribute('aria-pressed',String(!register));$('#tab-register').setAttribute('aria-pressed',String(register));$('#auth-error').textContent='';}
function requireLogin(){setAuthMode('login');openDialog($('#auth-dialog'));}
async function handleAuth(event) {
  event.preventDefault();
  $('#auth-error').textContent='';
  const button=$('#auth-submit');
  if(button.disabled) return;
  const registering=state.authMode==='register';
  button.disabled=true;
  $('#tab-login').disabled=true;
  $('#tab-register').disabled=true;
  button.textContent=registering?'Creating account…':'Logging in…';
  try {
    const email=$('#auth-email').value.trim(), password=$('#auth-password').value;
    if(registering) {
      await request('/auth/register',{method:'POST',auth:false,data:{
        username:$('#auth-name').value.trim(),role:$('#auth-role').value,email,password
      }});
      notify('Account created! You can now log in.');
      setAuthMode('login');
      $('#auth-password').value='';
      return;
    }
    const result=await request('/auth/login',{method:'POST',auth:false,data:{email,password}});
    API.setToken(result.access_token);
    state.sessionVersion++;
    state.user=result.user;
    $('#auth-form').reset();
    closeDialog($('#auth-dialog'));
    loginUI();
    notify('Welcome back, '+state.user.username+'!');
    await loadDashboard();
  } catch(error) { $('#auth-error').textContent=error.message; }
  finally {
    button.disabled=false;
    $('#tab-login').disabled=false;
    $('#tab-register').disabled=false;
    button.textContent=state.authMode==='register'?'Create account':'Log in';
  }
}
function card(opportunity,index){const card=el('article',{className:'opportunity-card'}),top=el('div',{className:'card-top'},[el('span',{className:'category-tag',text:opportunity.category}),el('span',{className:'card-num',text:'#'+opportunity.id})]);const bottom=el('div',{className:'card-bottom'});bottom.append(el('span',{className:'card-location',text:'⌖  '+opportunity.location}));const button=el('button',{className:'card-action',type:'button',text:'View details ↗',dataset:{id:opportunity.id}});button.addEventListener('click',()=>showDetails(opportunity.id));bottom.append(button);card.append(top,el('h3',{text:opportunity.title}),el('p',{className:'card-description',text:opportunity.description}),bottom);return card;}
function empty(message,title='Nothing here yet'){return el('div',{className:'empty-state'},[el('div',{className:'empty-icon',text:'✳'}),el('h3',{text:title}),el('p',{text:message})]);}
function renderOpportunities() {
  const grid=$('#opportunity-grid');
  grid.replaceChildren();
  state.opportunities.forEach((o,i)=>grid.append(card(o,i)));
  if(!state.opportunities.length) grid.append(empty('Try another keyword or clear your filters.','No matching opportunities'));
  $('#result-count').textContent=state.opportunities.length+' displayed';
  $('#load-more').classList.toggle('hidden',!state.more);
}
async function loadOpportunities(reset=true) {
  if(!reset && (state.listLoading || !state.more)) return;
  const version=++state.listVersion;
  const grid=$('#opportunity-grid');
  const more=$('#load-more');
  state.listLoading=true;
  more.disabled=true;
  $('#retry-list').classList.add('hidden');
  grid.setAttribute('aria-busy','true');
  showStatus('#list-status','Loading opportunities…');
  if(reset) {
    state.offset=0;
    state.opportunities=[];
    state.more=false;
    grid.replaceChildren();
    $('#result-count').textContent='';
    more.classList.add('hidden');
  }
  try {
    const params=new URLSearchParams({skip:String(state.offset),limit:String(state.pageSize)});
    Object.entries(state.filters).forEach(([key,value])=>{if(value) params.set(key,value);});
    const data=await request('/opportunities?'+params,{auth:false});
    if(version!==state.listVersion) return;
    state.opportunities.push(...data);
    state.offset+=data.length;
    state.more=data.length===state.pageSize;
    showStatus('#list-status','');
    renderOpportunities();
  } catch(error) {
    if(version!==state.listVersion) return;
    showStatus('#list-status',error.message);
    if(!state.opportunities.length) grid.replaceChildren(empty('Check your connection and try again.','Could not load opportunities'));
    more.classList.add('hidden');
    $('#retry-list').classList.remove('hidden');
  } finally {
    if(version===state.listVersion) {
      state.listLoading=false;
      more.disabled=false;
      grid.setAttribute('aria-busy','false');
    }
  }
}
async function showDetails(id) {
  const version=++state.detailVersion;
  const dialog=$('#details-dialog'),content=$('#details-content');
  content.replaceChildren(el('h2',{id:'details-title',text:'Loading details…'}));
  openDialog(dialog);
  try {
    const o=await request('/opportunities/'+id,{auth:false});
    if(version!==state.detailVersion || !dialog.open) return;
    content.replaceChildren(el('span',{className:'category-tag',text:o.category}),
      el('h2',{id:'details-title',text:o.title}),
      el('div',{className:'detail-meta'},[el('span',{text:'⌖ '+o.location}),el('span',{text:'Posted '+new Date(o.created_at).toLocaleDateString()})]),
      el('h3',{text:'About this opportunity'}),el('p',{className:'detail-description',text:o.description}));
    const actions=el('div',{className:'detail-actions'});
    const errorLine=el('p',{className:'form-error',role:'alert'});
    content.append(actions,errorLine);
    if(!state.user) {
      const b=el('button',{type:'button',className:'btn btn-primary',text:'Log in to apply'});
      b.addEventListener('click',()=>{closeDialog(dialog);requireLogin();});
      actions.append(b);
    } else if(state.user.role==='student') {
      const b=el('button',{type:'button',className:'btn btn-primary',text:'Checking application…'});
      b.disabled=true;
      actions.append(b);
      const apps=await request('/applications/me');
      if(version!==state.detailVersion || !dialog.open) return;
      state.applications=apps;
      const current=apps.find(a=>a.opportunity_id===o.id);
      b.disabled=Boolean(current);
      b.textContent=current?'Already applied ('+current.status+')':'Apply now';
      b.addEventListener('click',()=>applyOpportunity(o.id,b,errorLine));
    } else if(state.user.id===o.organizer_id) {
      const b=el('button',{type:'button',className:'btn btn-outline',text:'Edit opportunity'});
      b.addEventListener('click',()=>{closeDialog(dialog);showEditor(o);});
      actions.append(b);
    }
  } catch(error) {
    if(version!==state.detailVersion || !dialog.open) return;
    const retry=el('button',{className:'btn btn-outline',type:'button',text:'Retry'});
    retry.addEventListener('click',()=>showDetails(id));
    content.replaceChildren(el('h2',{id:'details-title',text:'Unable to load'}),el('p',{text:error.message}),retry);
  }
}
async function applyOpportunity(id,button,errorLine) {
  if(button.disabled) return;
  button.disabled=true;
  button.textContent='Applying…';
  errorLine.textContent='';
  const session=state.sessionVersion;
  try {
    await request('/opportunities/'+id+'/applications',{method:'POST'});
    if(session!==state.sessionVersion) return;
    notify('Application submitted!');
    closeDialog($('#details-dialog'));
    await loadDashboard();
  } catch(error) {
    if(session!==state.sessionVersion) return;
    button.disabled=error.status===409;
    button.textContent=error.status===409?'Already applied':'Apply now';
    errorLine.textContent=error.message;
  }
}
function showEditor(opportunity=null){$('#editor-form').reset();$('#editor-error').textContent='';$('#edit-id').value=opportunity?.id??'';$('#editor-title').textContent=opportunity?'Edit opportunity':'Create an opportunity';$('#save-opportunity').textContent=opportunity?'Save changes':'Publish opportunity';if(opportunity){$('#edit-title').value=opportunity.title;$('#edit-category').value=opportunity.category;$('#edit-location').value=opportunity.location;$('#edit-description').value=opportunity.description;}openDialog($('#editor-dialog'));}
async function saveEditor(event){event.preventDefault();const id=$('#edit-id').value,button=$('#save-opportunity');$('#editor-error').textContent='';const data={title:$('#edit-title').value.trim(),category:$('#edit-category').value.trim(),location:$('#edit-location').value.trim(),description:$('#edit-description').value.trim()};if(Object.values(data).some(v=>!v)){ $('#editor-error').textContent='Complete all fields before saving.';return; }if(button.disabled)return;button.disabled=true;const label=button.textContent;button.textContent='Saving…';try{await request(id?`/opportunities/${id}`:'/opportunities',{method:id?'PUT':'POST',data});closeDialog($('#editor-dialog'));notify(id?'Opportunity updated.':'Opportunity published.');await Promise.all([loadOpportunities(),loadDashboard()]);}catch(error){$('#editor-error').textContent=error.message;}finally{button.disabled=false;button.textContent=label;}}
async function removeOpportunity(id,title,button){if(button.disabled)return;if(!confirm(`Delete “${title}”? This cannot be undone.`))return;button.disabled=true;try{await request(`/opportunities/${id}`,{method:'DELETE'});notify('Opportunity deleted.');await Promise.all([loadOpportunities(),loadDashboard()]);}catch(error){notify(error.message,true);}finally{button.disabled=false;}}
function table(headers,rows){const wrap=el('div',{className:'data-table-wrap'}),table=el('table',{className:'data-table'}),head=el('thead'),body=el('tbody');head.append(el('tr',{},headers.map(h=>el('th',{scope:'col',text:h}))));rows.forEach(cells=>body.append(el('tr',{},cells.map(c=>{const td=el('td');if(c instanceof Node)td.append(c);else td.textContent=escapeText(c);return td;}))));table.append(head,body);wrap.append(table);return wrap;}
function pill(status){return el('span',{className:`status-pill ${status}`,text:status});}
function renderMyApplications(apps,byId){const panel=el('div',{className:'dashboard-panel'},[el('h3',{text:'My applications'})]);if(!apps.length){panel.append(empty('Explore opportunities above and apply to start your volunteering journey.','No applications yet'));return panel;}panel.append(table(['Opportunity','Status','Applied on','Completed on'],apps.map(a=>[byId.get(a.opportunity_id)||`Opportunity #${a.opportunity_id}`,pill(a.status),new Date(a.applied_at).toLocaleDateString(),a.completed_at?new Date(a.completed_at).toLocaleDateString():'—'])));return panel;}
async function getMyOpportunities(userId) {
  const all=[];
  let skip=0;
  while(true) {
    const page=await request('/opportunities?'+new URLSearchParams({
      skip:String(skip),limit:'100',organizer_id:String(userId)
    }),{auth:false});
    all.push(...page);
    skip+=page.length;
    if(page.length<100) return all;
  }
}
async function applicationTitles(apps) {
  const titles=new Map(state.opportunities.map(o=>[o.id,o.title]));
  for(const id of new Set(apps.map(a=>a.opportunity_id))) {
    if(!titles.has(id)) {
      try { const o=await request('/opportunities/'+id,{auth:false}); titles.set(id,o.title); }
      catch { titles.set(id,'Opportunity #'+id); }
    }
  }
  return titles;
}
function dashboardStart(message) {
  $('#dashboard-content').setAttribute('aria-busy','true');
  $('#retry-dashboard').classList.add('hidden');
  showStatus('#dashboard-status',message);
}
function dashboardEnd(version) {
  if(version===state.dashboardVersion) $('#dashboard-content').setAttribute('aria-busy','false');
}
function dashboardError(error,content) {
  showStatus('#dashboard-status',error.message);
  content.replaceChildren(el('div',{className:'alert error',text:'Could not load your dashboard. Please try again.'}));
  $('#retry-dashboard').classList.remove('hidden');
}
async function loadDashboard() {
  if(!state.user) return;
  const version=++state.dashboardVersion;
  const user=state.user,content=$('#dashboard-content');
  content.replaceChildren();
  dashboardStart('Loading dashboard…');
  try {
    if(user.role==='student') {
      const apps=await request('/applications/me');
      const titles=await applicationTitles(apps);
      if(version!==state.dashboardVersion) return;
      state.applications=apps;
      content.replaceChildren(renderMyApplications(apps,titles));
    } else {
      const own=await getMyOpportunities(user.id);
      if(version!==state.dashboardVersion) return;
      const panel=el('div',{className:'dashboard-panel'},[el('h3',{text:'Your opportunities'})]);
      if(!own.length) {
        panel.append(empty('Create your first opportunity to invite volunteers.','No opportunities published'));
      } else {
        panel.append(table(['Title','Category','Location','Actions'],own.map(o=>{
          const actions=el('div',{className:'row-actions'});
          const edit=makeButton('Edit','edit'),manage=makeButton('Applications','manage'),remove=makeButton('Delete','delete','danger-button');
          edit.addEventListener('click',()=>showEditor(o));
          manage.addEventListener('click',()=>showApplicants(o));
          remove.addEventListener('click',()=>removeOpportunity(o.id,o.title,remove));
          actions.append(edit,manage,remove);
          return [o.title,o.category,o.location,actions];
        })));
      }
      content.replaceChildren(panel);
    }
    showStatus('#dashboard-status','');
  } catch(error) {
    if(version===state.dashboardVersion) dashboardError(error,content);
  } finally { dashboardEnd(version); }
}
async function showApplicants(opportunity) {
  const version=++state.dashboardVersion;
  const content=$('#dashboard-content');
  const panel=el('div',{className:'dashboard-panel'},[el('h3',{text:'Applications · '+opportunity.title})]);
  const back=el('button',{type:'button',className:'btn btn-outline btn-small',text:'← Back to my opportunities'});
  back.addEventListener('click',loadDashboard);
  panel.append(back);
  content.replaceChildren(panel);
  dashboardStart('Loading applications…');
  try {
    const apps=await request('/opportunities/'+opportunity.id+'/applications');
    if(version!==state.dashboardVersion) return;
    if(!apps.length) panel.append(empty('Applications will appear here once students apply.','No applicants yet'));
    else panel.append(table(['Volunteer','Status','Applied','Completed','Actions'],apps.map(a=>{
      const actions=el('div',{className:'row-actions'});
      const possible=a.status==='pending'?['approved','rejected']:a.status==='approved'?['completed']:[];
      const labels={approved:'Approve',rejected:'Reject',completed:'Mark completed'};
      possible.forEach(decision=>{
        const b=makeButton(labels[decision],'decide');
        b.addEventListener('click',()=>decideApplication(a.id,decision,opportunity,actions));
        actions.append(b);
      });
      return ['Student #'+a.student_id,pill(a.status),new Date(a.applied_at).toLocaleDateString(),
        a.completed_at?new Date(a.completed_at).toLocaleDateString():'—',actions.childNodes.length?actions:'—'];
    })));
    showStatus('#dashboard-status','');
  } catch(error) {
    if(version!==state.dashboardVersion) return;
    showStatus('#dashboard-status',error.message);
    const retry=el('button',{className:'btn btn-outline',type:'button',text:'Retry applications'});
    retry.addEventListener('click',()=>showApplicants(opportunity));
    panel.append(el('p',{className:'alert error',text:error.message}),retry);
  } finally { dashboardEnd(version); }
}
async function decideApplication(id,status,opportunity,actions) {
  const buttons=[...actions.querySelectorAll('button')];
  if(buttons.some(b=>b.disabled)) return;
  buttons.forEach(b=>b.disabled=true);
  const version=state.dashboardVersion;
  try {
    await request('/applications/'+id+'/decision',{method:'PATCH',data:{status}});
    if(version!==state.dashboardVersion) return;
    notify('Application '+status+'.');
    await showApplicants(opportunity);
  } catch(error) {
    if(version!==state.dashboardVersion) return;
    notify(error.message,true);
    if(error.status===409) await showApplicants(opportunity);
  } finally { buttons.forEach(b=>b.disabled=false); }
}
function updateCurrentNav(){const inDashboard=location.hash==='#dashboard'&&Boolean(state.user);document.querySelectorAll('[data-nav]').forEach(link=>{if(link.dataset.nav===(inDashboard?'dashboard':'discover'))link.setAttribute('aria-current','page');else link.removeAttribute('aria-current');});if(inDashboard)loadDashboard();}
document.addEventListener('DOMContentLoaded',()=>{
 document.querySelectorAll('.close-dialog').forEach(button=>button.addEventListener('click',()=>closeDialog(button.closest('dialog'))));
 $('#open-auth').addEventListener('click',requireLogin);$('#logout').addEventListener('click',()=>logout());
 $('#tab-login').addEventListener('click',()=>setAuthMode('login'));$('#tab-register').addEventListener('click',()=>setAuthMode('register'));
 $('#auth-form').addEventListener('submit',handleAuth);$('#editor-form').addEventListener('submit',saveEditor);
 $('#new-opportunity').addEventListener('click',()=>showEditor());
 $('#filter-form').addEventListener('submit',event=>{event.preventDefault();state.filters={category:$('#category-filter').value.trim(),location:$('#location-filter').value.trim(),keyword:$('#search-input').value.trim()};loadOpportunities();});
 $('#clear-filters').addEventListener('click',()=>{$('#filter-form').reset();state.filters={category:'',location:'',keyword:''};loadOpportunities();});
 $('#load-more').addEventListener('click',()=>loadOpportunities(false));
 $('#retry-list').addEventListener('click',()=>loadOpportunities());
 $('#retry-dashboard').addEventListener('click',loadDashboard);
 window.addEventListener('hashchange',updateCurrentNav);loginUI();loadOpportunities();restoreSession().then(updateCurrentNav);
});
