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
        await Expect("document.querySelector('dialog video')?.duration>112 && document.querySelector('video').videoWidth===1280");
        await view.ExecuteScriptAsync("document.querySelector('video').pause();document.querySelector('video').currentTime=43");
        await Expect("document.querySelector('video').readyState>=2 && !document.querySelector('video').seeking");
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
        File.WriteAllText(Path.Combine(store,"ok.txt"),"tutorial / H3 / C / C2 / motion / pause / next / 1.3 mm / comparison / design / hardware / packages / export dialog / fallback");
        Close();
    }

    async Task Expect(string test)
    {
        for (int attempt=0; attempt<180; attempt++) {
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
