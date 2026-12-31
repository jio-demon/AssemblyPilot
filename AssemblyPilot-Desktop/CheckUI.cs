using System;
using System.IO;
using System.Threading.Tasks;
using Microsoft.Web.WebView2.Core;

partial class Pilot
{
    async Task CheckUI()
    {
        view.CoreWebView2.IsMuted = true;
        await Expect("document.querySelectorAll('.project').length>=2");
        await Preview("home");
        await view.ExecuteScriptAsync("document.querySelector('.tutorialButton').click()");
        await Expect("document.querySelector('dialog video')?.duration>288 && document.querySelector('video').videoWidth===1792");
        await view.ExecuteScriptAsync("document.querySelector('video').pause();document.querySelector('[data-seek=\"183\"]').click()");
        await Expect("document.querySelector('video').readyState>=2 && !document.querySelector('video').seeking && Math.abs(document.querySelector('video').currentTime-183)<.1");
        await Preview("tutorial");
        await view.ExecuteScriptAsync("document.querySelector('dialog .bare').click()");
        await view.ExecuteScriptAsync("document.querySelector('.project').click()");
        await Expect("document.querySelector('.choices')");
        await view.ExecuteScriptAsync("document.querySelectorAll('.choices button')[2].click()");
        await Expect("document.querySelector('.bad.verdict') && !document.querySelector('.toast')");
        await Preview("blocked");
        await view.ExecuteScriptAsync("document.querySelector('button[title=演示视图]').click()");
        await Expect("document.querySelector('.startMotion')?.disabled");
        await view.ExecuteScriptAsync("document.querySelector('button[title=退出演示]').click()");
        await view.ExecuteScriptAsync("document.querySelector('.pane .primary').click()");
        await Expect("document.querySelector('.selection') && document.querySelector('.fallback')");
        await view.ExecuteScriptAsync("document.querySelector('.pane button.full:not(.primary)').click()");
        await Expect("document.querySelector('.good.verdict') && !document.querySelector('.toast')");
        await view.ExecuteScriptAsync("document.querySelector('.pane details').open=true");
        await Expect("document.body.innerText.includes('1.3 mm')");
        await view.ExecuteScriptAsync("document.querySelector('button[title=演示视图]').click()");
        await Expect("document.querySelector('.startMotion:enabled')");
        await view.ExecuteScriptAsync("document.querySelector('.startMotion').click()");
        await Expect("document.querySelector('.motionMap') && document.querySelector('.transport input').valueAsNumber>100");
        await view.ExecuteScriptAsync("document.querySelector('.toggleMotion').click();document.querySelector('button[title=下一步]').click()");
        await Expect("document.querySelector('.stepIndex')?.innerText==='2 / 14' && document.querySelector('.toggleMotion').innerText==='继续'");
        await view.ExecuteScriptAsync("document.querySelector('button[title=结束播放]').click()");
        await Expect("document.querySelector('.startMotion')");
        await view.ExecuteScriptAsync("document.querySelector('button[title=退出演示]').click()");
        await view.ExecuteScriptAsync("document.querySelectorAll('nav button')[1].click()");
        await Expect("document.querySelector('.compare')");
        await Preview("compare");
        await view.ExecuteScriptAsync("document.querySelectorAll('nav button')[3].click()");
        await Expect("document.querySelector('.volume') && document.body.innerText.includes('旋入 2.4 mm')");
        await Preview("design");
        await view.ExecuteScriptAsync("document.querySelector('.pane form details').open=true; const side=document.querySelector('input[name=side]');side.value='4'; side.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('.pane form').requestSubmit()");
        await Expect("document.querySelector('.volume strong')?.innerText.includes('118') && !document.querySelector('.toast')");
        await view.ExecuteScriptAsync("document.querySelectorAll('nav button')[4].click()");
        await Expect("document.querySelectorAll('.channel').length===5 && document.querySelector('.channel b').textContent==='PCB'");
        await Preview("channels");
        await view.ExecuteScriptAsync("document.querySelector('.channel').open=true");
        await Expect("document.body.innerText.includes('暂缓制造') && !document.querySelector('.channel form')");
        await Preview("packages");
        await view.ExecuteScriptAsync("document.querySelector('header .primary').click()");
        await Expect("document.querySelector('dialog') && document.body.innerText.includes('仅供评审')");
        await view.ExecuteScriptAsync("document.querySelector('dialog .bare').click()");
        await view.ExecuteScriptAsync("document.querySelector('.aiLaunch').click()");
        await Expect("document.querySelector('.aiConfig input[type=password]')");
        await view.ExecuteScriptAsync("document.querySelector('dialog .bare').click()");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('header button')).find(item=>item.innerText==='Skill 中心').click()");
        await Expect("document.querySelectorAll('.aps-list button').length===8");
        await view.ExecuteScriptAsync("document.querySelector('dialog .bare').click()");
        string project = Path.GetFullPath(Path.Combine(root,@"..\..\KeyMini\KeyMini.eprj3"));
        await view.ExecuteScriptAsync("chrome.webview.postMessage({action:'open',path:"+json.Serialize(project)+"})");
        await Expect("document.querySelector('.aiDesk .fallback') && document.querySelectorAll('.aiTasks button:disabled').length===8");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('.aiTasks button')).find(item=>item.innerText==='本地整机').click()");
        await Expect("document.querySelector('.aiAccept .primary:enabled') && document.body.innerText.includes('key_SW1') && document.querySelector('.treeFoot button').offsetHeight>0");
        await Preview("ai-workbench");
        await view.ExecuteScriptAsync("document.querySelector('.aiAccept .primary').click()");
        await Expect("!document.querySelector('.aiAccept') && document.querySelector('.aiCaption button')");
        await view.ExecuteScriptAsync("document.querySelector('.aiCaption button').click()");
        await Expect("document.querySelector('.aiCaption input')?.valueAsNumber>150");
        await view.ExecuteScriptAsync("document.querySelector('[title=结束回放]').click();document.querySelectorAll('.aiDesk nav button')[3].click()");
        await Expect("document.querySelector('.aiIssue') && document.body.innerText.includes('本地参数调整')");
        await view.ExecuteScriptAsync("document.querySelectorAll('.aiDesk nav button')[2].click()");
        await Expect("document.querySelectorAll('.fitReport button').length>=10 && document.body.innerText.includes('目标净隙')");
        await view.ExecuteScriptAsync("document.querySelector('.fitReport + button').click()");
        await Expect("document.querySelector('.aiAccept .primary:enabled') && document.body.innerText.includes('对照当前方案')");
        await view.ExecuteScriptAsync("document.querySelectorAll('.aiDesk nav button')[1].click()");
        await Expect("document.querySelector('input[name=shellTol]').valueAsNumber===0.15");
        await view.ExecuteScriptAsync("document.querySelectorAll('.aiDesk nav button')[4].click()");
        await Expect("document.querySelector('.trialPanel .full:enabled') && document.body.innerText.includes('单核')");
        await view.ExecuteScriptAsync("document.querySelector('.trialPanel .full').click()");
        await Expect("document.querySelectorAll('.trialPart').length===2 && !document.querySelector('.trialPanel button.primary:enabled')");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('.trialPanel button')).find(item=>item.innerText==='本地试装').click()");
        await Expect("document.querySelector('.trialPanel .aiAnswer') && document.body.innerText.includes('导入机械件') && document.body.innerText.includes('08b_knob.step') && document.querySelector('.trialPart summary').textContent.includes('键帽')");
        await view.ExecuteScriptAsync("document.querySelector('.trialPart').open=true");
        await Expect("document.querySelector('.trialPart select').offsetWidth>45 && document.body.innerText.includes('转角 Y/X/Z')");
        await Expect("document.querySelectorAll('.workflow button').length===9 && document.querySelector('.dropParts')");
        await Preview("trial-manager");
        await view.ExecuteScriptAsync("document.querySelectorAll('.workflow button')[3].click()");
        await Expect("document.body.innerText.includes('设置配合')");
        await view.ExecuteScriptAsync("document.querySelector('.trialPart').open=true;var angle=document.querySelectorAll('.trialPart fieldset select')[2];angle.value='90';angle.dispatchEvent(new Event('change',{bubbles:true}))");
        await Expect("document.querySelector('.aiAccept .primary').disabled && document.querySelector('.aiDesk .run button').disabled && document.body.innerText.includes('修改未验证')");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('.aiStatus button')).find(item=>item.innerText==='撤销修改').click()");
        await Expect("!document.querySelector('.aiDesk .run button').disabled && !document.querySelector('.aiAccept .primary').disabled");
        await view.ExecuteScriptAsync("document.querySelectorAll('.workflow button')[1].click()");
        await Expect("document.querySelectorAll('.batchList label').length===2");
        await view.ExecuteScriptAsync("document.querySelector('.batchList input').click()");
        await Expect("Array.from(document.querySelectorAll('.partManager button:enabled')).some(item=>item.innerText==='复制')");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('.partManager button')).find(item=>item.innerText==='复制').click()");
        await Expect("document.querySelectorAll('.batchList label').length===3 && document.querySelector('.aiDesk .run button').disabled");
        await view.ExecuteScriptAsync("Array.from(document.querySelectorAll('.partManager button')).find(item=>item.innerText==='撤销批次').click()");
        await Expect("document.querySelectorAll('.batchList label').length===2 && !document.querySelector('.aiDesk .run button').disabled");
        await view.ExecuteScriptAsync("document.querySelectorAll('.workflow button')[7].click()");
        await Expect("document.body.innerText.includes('与父版本对比')");
        await Preview("trial-review");
        File.WriteAllText(Path.Combine(store,"ok.txt"),"tutorial / H3 / C / C2 / motion / pause / next / 1.3 mm / comparison / design / hardware / packages / export dialog / fallback / AI settings / skills / KeyMini / assembly / accept / playback / history / batch / trial");
        Close();
    }

    async Task Expect(string test)
    {
        for (int attempt=0; attempt<600; attempt++) {
            await Task.Delay(200);
            if (await view.ExecuteScriptAsync("Boolean("+test+")") == "true") return;
        }
        throw new Exception(test+"\n"+await view.ExecuteScriptAsync("document.body.innerText"));
    }

    async Task Preview(string name)
    {
        using (var file=File.Create(Path.Combine(store,name+".png"))) {
            await view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,file);
        }
    }
}
