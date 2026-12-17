async function runTest(){
  const wait=async predicate=>{
    for(let n=0;n<180;n++){
      if(predicate())return
      await new Promise(resolve=>setTimeout(resolve,100))
    }
    throw Error('timeout '+$('out').textContent+' '+planMessage.textContent)
  }
  await wait(()=>targetMenu.value==='sample:demo')
  if(document.querySelector('#assistant-mode'))throw Error('Mode still visible')
  const send=async text=>{
    promptInput.value=text
    $('home-ask-form').requestSubmit()
    await wait(()=>!promptInput.disabled)
  }
  await send('Do it')
  if(!planMessage.textContent.includes('Try a question')||planDialog.open)throw Error('No clarification')
  await send('What port is configured?')
  if(askHistory.length!==2||askHistory[0].content!=='What port is configured?'||!askHistory[1].citations.length||$('ask-panel').hidden)throw Error('Question failed')
  if((await api('recent')).scans.length)throw Error('Unexpected saved scan')
  await showHome()
  await send('Scan the selected source for port conflicts')
  if(!planDialog.open||!$('plan-name-row').hidden||$('plan-focus').value!=='port conflicts')throw Error('Scan misrouted')
  $('plan-cancel').click()
  const draft=()=>send('Create project Release and scan it for port conflicts')
  await draft()
  $('plan-cancel').click()
  if((await api('projects')).projects.length)throw Error('Unexpected project')
  await draft()
  if($('plan-focus').value!=='port conflicts')throw Error('Focus missing')
  $('plan-apply').click()
  await wait(()=>!$('focus-row').hidden)
  if(pack.documents.length!==3||activeProject.name!=='Release'||(await api('recent')).scans.length)throw Error('Review failed')
  $('analyze').click()
  await wait(()=>result?.scan_id&&!busy)
  if(result.usage.audit_focus!=='port conflicts')throw Error('Wrong focus')
  await showHome()
  await send('Scan project Release for drift')
  if(!planDialog.open||!$('plan-target').textContent.includes('Release'))throw Error('Named project failed')
  $('plan-cancel').click()
  await send('Create project Only')
  $('plan-apply').click()
  await wait(()=>planMessage.textContent==='Created Only.')
  if((await api('projects')).projects.length!==2||(await api('recent')).scans.length!==1)throw Error('Unexpected side effects')
  document.title='PASSED'
}
window.onunhandledrejection=e=>document.title='ERROR '+e.reason;runTest().catch(e=>{if(!document.title.startsWith('ERROR'))document.title='FAILED '+e.message})
