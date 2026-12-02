# -*- coding: utf-8 -*-
"""
龙虎榜席位资金看板生成器（dragon-tiger-flow）

读取 aggregate.py 输出的聚合 JSON，生成单文件自包含 HTML 看板。
版面规则遵循 UI_Design.md V1.0（Apple HIG）：
  - 桌面 Web 看板 1440×900，最小 1024；macOS 字号口径（正文 13px）
  - 设计 token 语义色 + 浅/深双主题（跟随系统 + 页面内切换）
  - 卡片圆角 12px、1px 分隔线分层、无重投影
  - 分段控件切换榜单类型、图表颜色+数值双编码、无障碍替代文本
  - 单文件、内联 ECharts、零外部 http 依赖

偏差记录（UI_Design.md §8.9）：HIG 的 red 语义复用为「买入/净流入」、
green 复用为「卖出/净流出」，遵循 A 股红涨绿跌惯例（与欧美相反）。

依赖：仅 Python 标准库；echarts.min.js 需与脚本同目录。
"""

import argparse
import json
import os
from datetime import datetime

BIZ_JS = r"""
var AGG = __DATA_JSON__;
var LAYER_ORDER = ['daily','three_day','abnormal'];
var LAYER_LABEL = {daily:'单日榜',three_day:'三日累计榜',abnormal:'严重异常累计榜'};
var codes = Object.keys(AGG.stocks);
var curCode = codes[0] || '';
var curLayer = 'daily';

function isDark(){
  var t = document.documentElement.getAttribute('data-theme');
  if(t==='dark') return true;
  if(t==='light') return false;
  return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
}
function C(){
  return isDark()
    ? {up:'#FF4245',down:'#30D158',text:'#FFFFFF',label2:'rgba(235,235,245,.60)',
       axis:'rgba(235,235,245,.60)',grid:'rgba(84,84,88,.45)',tipBg:'rgba(28,28,30,.96)',
       tipBorder:'rgba(84,84,88,.60)',slot:'rgba(120,120,128,.18)'}
    : {up:'#FF383C',down:'#34C759',text:'#000000',label2:'rgba(60,60,67,.60)',
       axis:'rgba(60,60,67,.60)',grid:'rgba(60,60,67,.20)',tipBg:'rgba(255,255,255,.97)',
       tipBorder:'rgba(60,60,67,.20)',slot:'rgba(120,120,128,.12)'};
}
function layerOf(code, lt){
  return AGG.stocks[code] && AGG.stocks[code].layers[lt];
}
function hasData(lt){
  return codes.some(function(c){ var l=layerOf(c,lt); return l && l.records>0; });
}
function yi(v){ var a=Math.abs(v); return a>=1000?(v/10000).toFixed(2)+'亿':v.toFixed(0)+'万'; }
function sign(v){ return (v>=0?'+':'')+v.toFixed(0)+'万'; }
function grad(pos,c){
  var base = pos?c.up:c.down;
  return new echarts.graphic.LinearGradient(0,0,1,0,[
    {offset:0,color:pos?'rgba(255,56,60,.25)':'rgba(52,199,89,.25)'},
    {offset:1,color:base}
  ]);
}
function emptyOption(c){
  return {backgroundColor:'transparent',
    graphic:[{type:'text',left:'center',top:'middle',
      style:{text:'该榜单类型在统计窗口内无披露数据',fill:c.label2,fontSize:13}}]};
}

var c1=echarts.init(document.getElementById('c1'));
var c2=echarts.init(document.getElementById('c2'));
var c3=echarts.init(document.getElementById('c3'));

function tipNet(p){
  var d=p[0], c=C();
  return '<div style="font-weight:600;margin-bottom:4px;color:'+c.text+'">'+d.name+'</div>'+
    '<div style="color:'+(d.value>=0?c.up:c.down)+'">净额 '+sign(d.value)+'</div>';
}

function drawC1(){
  var c=C();
  if(!hasData(curLayer)){ c1.setOption(emptyOption(c),true); return; }
  var names=[] , vals=[];
  codes.forEach(function(k){
    var l=layerOf(k,curLayer);
    names.push(AGG.stocks[k].name+(l&&l.records?'':'(无)'));
    vals.push(l?l.net:0);
  });
  c1.setOption({
    backgroundColor:'transparent',animationDuration:600,animationEasing:'cubicOut',
    tooltip:{trigger:'axis',axisPointer:{type:'shadow'},backgroundColor:c.tipBg,
      borderColor:c.tipBorder,borderWidth:1,textStyle:{color:c.text,fontSize:12},
      extraCssText:'border-radius:10px;',formatter:tipNet},
    grid:{left:100,right:74,top:8,bottom:24},
    xAxis:{type:'value',axisLabel:{color:c.label2,fontSize:11,formatter:function(v){return (v/10000)+'亿';}},
      splitLine:{lineStyle:{color:c.grid,type:'dashed'}},axisLine:{show:false},axisTick:{show:false}},
    yAxis:{type:'category',data:names,axisLabel:{color:c.text,fontSize:12},axisTick:{show:false},axisLine:{show:false}},
    series:[{type:'bar',data:vals.map(function(v){return {value:v,itemStyle:{color:grad(v>=0,c),borderRadius:[0,5,5,0]}};}),barWidth:18,
      showBackground:true,backgroundStyle:{color:c.slot,borderRadius:5},
      label:{show:true,position:'right',color:c.text,fontSize:12,fontWeight:600,
        formatter:function(p){return (p.value>=0?'+':'')+yi(p.value);}}}]
  },true);
}
function drawC2(){
  var c=C(), l=layerOf(curCode,curLayer);
  if(!l || !l.seats.length){ c2.setOption(emptyOption(c),true); document.getElementById('c2').style.height='240px'; c2.resize(); return; }
  var seats=l.seats.slice().sort(function(a,b){return b[3]-a[3];});
  var h=Math.max(300,seats.length*22);
  document.getElementById('c2').style.height=h+'px';
  c2.setOption({
    backgroundColor:'transparent',animationDuration:600,animationEasing:'cubicOut',
    tooltip:{trigger:'axis',axisPointer:{type:'shadow'},backgroundColor:c.tipBg,
      borderColor:c.tipBorder,borderWidth:1,textStyle:{color:c.text,fontSize:12},
      extraCssText:'border-radius:10px;',formatter:tipNet},
    grid:{left:190,right:70,top:6,bottom:24},
    xAxis:{type:'value',axisLabel:{color:c.label2,fontSize:11,formatter:function(v){return (v/10000)+'亿';}},
      splitLine:{lineStyle:{color:c.grid,type:'dashed'}},axisLine:{show:false},axisTick:{show:false}},
    yAxis:{type:'category',data:seats.map(function(s){return s[0];}),axisLabel:{color:c.axis,fontSize:11},axisTick:{show:false},axisLine:{show:false}},
    series:[{type:'bar',data:seats.map(function(s){return {value:s[3],itemStyle:{color:grad(s[3]>=0,c),borderRadius:[0,4,4,0]}};}),barWidth:11,
      showBackground:true,backgroundStyle:{color:c.slot,borderRadius:4},
      label:{show:true,position:'right',color:c.axis,fontSize:10,
        formatter:function(p){return (p.value>=0?'+':'')+yi(p.value);}}}]
  },true);
  c2.resize();
}
function drawC3(){
  var c=C(), l=layerOf(curCode,curLayer);
  if(!l || !l.seats.length){ c3.setOption(emptyOption(c),true); return; }
  var seats=l.seats.slice().sort(function(a,b){return (b[1]+b[2])-(a[1]+a[2]);}).slice(0,10);
  c3.setOption({
    backgroundColor:'transparent',animationDuration:600,animationEasing:'cubicOut',
    tooltip:{trigger:'axis',axisPointer:{type:'shadow'},backgroundColor:c.tipBg,
      borderColor:c.tipBorder,borderWidth:1,textStyle:{color:c.text,fontSize:12},extraCssText:'border-radius:10px;'},
    legend:{data:['买入','卖出'],top:2,right:4,textStyle:{color:c.axis,fontSize:12},itemWidth:12,itemHeight:8,icon:'roundRect'},
    grid:{left:190,right:40,top:38,bottom:24},
    xAxis:{type:'value',axisLabel:{color:c.label2,fontSize:11,formatter:function(v){return (v/10000)+'亿';}},
      splitLine:{lineStyle:{color:c.grid,type:'dashed'}},axisLine:{show:false},axisTick:{show:false}},
    yAxis:{type:'category',data:seats.map(function(s){return s[0];}),axisLabel:{color:c.axis,fontSize:11},axisTick:{show:false},axisLine:{show:false}},
    series:[
      {name:'买入',type:'bar',data:seats.map(function(s){return s[1];}),barWidth:9,
        itemStyle:{color:new echarts.graphic.LinearGradient(0,0,1,0,[{offset:0,color:'rgba(255,56,60,.28)'},{offset:1,color:c.up}]),borderRadius:[0,4,4,0]}},
      {name:'卖出',type:'bar',data:seats.map(function(s){return s[2];}),barWidth:9,
        itemStyle:{color:new echarts.graphic.LinearGradient(0,0,1,0,[{offset:0,color:'rgba(52,199,89,.28)'},{offset:1,color:c.down}]),borderRadius:[0,4,4,0]}}
    ]
  },true);
}
function renderTable(){
  var l=layerOf(curCode,curLayer);
  var h='<table><thead><tr><th>席位</th><th>买入(万)</th><th>卖出(万)</th><th>净额(万)</th><th>笔数</th></tr></thead><tbody>';
  if(l && l.seats.length){
    l.seats.slice().sort(function(a,b){return b[3]-a[3];}).forEach(function(s){
      h+='<tr><td class="seat">'+s[0]+'</td><td>'+s[1].toFixed(2)+'</td><td>'+s[2].toFixed(2)+
         '</td><td class="'+(s[3]>=0?'up':'down')+'">'+(s[3]>=0?'+':'')+s[3].toFixed(2)+'</td><td>'+s[4]+'</td></tr>';
    });
  } else {
    h+='<tr><td colspan="5" class="empty">该榜单类型在统计窗口内无披露数据</td></tr>';
  }
  document.getElementById('tbody').innerHTML=h+'</tbody></table>';
}
function renderKPI(){
  var c=C(), h='';
  codes.forEach(function(k,i){
    var l=layerOf(k,curLayer), net=l?l.net:0, n=AGG.stocks[k].name;
    var cls=net>=0?'up':'down', on=k===curCode?' on':'';
    var b=l?l.buy_total:0, s=l?l.sell_total:0;
    var pct=(b+s)>0?(b/(b+s)*100):50;
    h+='<button class="kpi'+on+(i===0?' hero':'')+'" data-code="'+k+'" aria-label="查看 '+n+' 席位明细">';
    h+='<span class="rank">#'+(i+1)+'</span>';
    h+='<div class="kpi-top"><span class="kpi-name">'+n+'</span><span class="kpi-code">'+k+'</span></div>';
    h+='<div class="kpi-net '+cls+'">'+(net>=0?'+':'')+yi(net)+'</div>';
    h+='<div class="kpi-label">席位净额合计 · '+LAYER_LABEL[curLayer]+'</div>';
    h+='<div class="meter"><i style="width:'+pct.toFixed(1)+'%"></i></div>';
    h+='<div class="kpi-sub"><span>买 <b class="up">'+yi(b)+'</b></span><span>卖 <b class="down">'+yi(s)+'</b></span></div>';
    h+='<div class="kpi-foot"><span>'+(l?l.days:0)+' 日 · '+(l?l.seat_count:0)+' 席位</span><span class="topseat">'+
       (l&&l.seats.length?l.seats[0][0]:'—')+'</span></div>';
    h+='</button>';
  });
  var host=document.getElementById('kpis');
  host.innerHTML=h;
  host.querySelectorAll('.kpi').forEach(function(el){el.addEventListener('click',function(){select(el.getAttribute('data-code'));});});
}
function renderTabs(){
  var h='';
  codes.forEach(function(k){
    var n=AGG.stocks[k].name;
    h+='<button class="tab'+(k===curCode?' on':'')+'" data-code="'+k+'">'+n+' '+k+'</button>';
  });
  document.getElementById('tabs').innerHTML=h;
  document.getElementById('tabs').querySelectorAll('.tab').forEach(function(t){
    t.addEventListener('click',function(){select(t.getAttribute('data-code'));});
  });
}
function select(code){
  curCode=code;
  var l=layerOf(code,curLayer);
  renderKPI();renderTabs();
  document.getElementById('subTitle').textContent=
    AGG.stocks[code].name+'（'+code+'）· '+LAYER_LABEL[curLayer]+' · '+(l?l.days:0)+' 日上榜 · '+(l?l.seat_count:0)+' 个席位';
  drawC2();drawC3();renderTable();
}
function setLayer(lt){
  curLayer=lt;
  document.querySelectorAll('.seg-layer button').forEach(function(b){b.classList.toggle('on',b.getAttribute('data-layer')===lt);});
  document.getElementById('layerNote').textContent=
    LAYER_LABEL[lt]+'口径'+(lt==='daily'?'（当日触发）':'（区间累计，与单日榜存在包含关系，不合并计算）');
  renderKPI();drawC1();drawC2();drawC3();renderTable();
  if(codes.indexOf(curCode)<0) curCode=codes[0];
  select(curCode);
}
function toggleView(mode){
  document.getElementById('c3wrap').style.display=mode==='chart'?'block':'none';
  document.getElementById('tablewrap').style.display=mode==='table'?'block':'none';
  document.querySelectorAll('.seg-view button').forEach(function(b){b.classList.toggle('on',b.getAttribute('data-mode')===mode);});
  if(mode==='chart')c3.resize();
}
function setTheme(t){
  if(t) document.documentElement.setAttribute('data-theme',t);
  else document.documentElement.removeAttribute('data-theme');
  document.getElementById('themeBtn').setAttribute('aria-label',isDark()?'切换到浅色外观':'切换到深色外观');
  drawC1();drawC2();drawC3();
}
window.addEventListener('resize',function(){c1.resize();c2.resize();c3.resize();});
document.getElementById('themeBtn').addEventListener('click',function(){
  setTheme(isDark()?'light':'dark');
});
document.querySelectorAll('.seg-layer button').forEach(function(b){
  b.addEventListener('click',function(){setLayer(b.getAttribute('data-layer'));});
});
document.querySelectorAll('.seg-view button').forEach(function(b){
  b.addEventListener('click',function(){toggleView(b.getAttribute('data-mode'));});
});
renderKPI();renderTabs();drawC1();drawC2();drawC3();renderTable();
setLayer('daily');
"""

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>龙虎榜席位资金看板</title>
<style>
:root{
  --font-sans:-apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
  --accent:#007AFF;--link:#007AFF;
  --red:#FF383C;--green:#34C759;
  --bg:#FFFFFF;--bg-secondary:#F2F2F7;--bg-tertiary:#FFFFFF;--bg-grouped:#F2F2F7;
  --label:#000000;--label-2:rgba(60,60,67,.60);--label-3:rgba(60,60,67,.30);
  --separator:rgba(60,60,67,.29);--fill:rgba(120,120,128,.20);
  --up:var(--red);--down:var(--green);
  --space-1:4px;--space-2:8px;--space-3:16px;--space-4:24px;--space-5:32px;
  --radius-control:10px;--radius-card:12px;--nav-h:44px;
}
[data-theme="dark"]{
  --accent:#0A84FF;--link:#0A84FF;--red:#FF4245;--green:#30D158;
  --bg:#000000;--bg-secondary:#1C1C1E;--bg-tertiary:#2C2C2E;--bg-grouped:#000000;
  --label:#FFFFFF;--label-2:rgba(235,235,245,.60);--label-3:rgba(235,235,245,.30);
  --separator:rgba(84,84,88,.60);--fill:rgba(120,120,128,.36);
}
@media (prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --accent:#0A84FF;--link:#0A84FF;--red:#FF4245;--green:#30D158;
    --bg:#000000;--bg-secondary:#1C1C1E;--bg-tertiary:#2C2C2E;--bg-grouped:#000000;
    --label:#FFFFFF;--label-2:rgba(235,235,245,.60);--label-3:rgba(235,235,245,.30);
    --separator:rgba(84,84,88,.60);--fill:rgba(120,120,128,.36);
  }
}
*{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth}
body{
  font:400 13px/16px var(--font-sans);
  color:var(--label);background:var(--bg-secondary);
  -webkit-font-smoothing:antialiased;min-height:100vh;
}
.wrap{max-width:1440px;min-width:1024px;margin:0 auto;padding:0 var(--space-4) 40px}

/* nav bar */
.navbar{
  height:var(--nav-h);display:flex;align-items:center;justify-content:space-between;
  position:sticky;top:0;z-index:20;
  background:color-mix(in srgb,var(--bg) 86%,transparent);
  backdrop-filter:blur(20px) saturate(180%);-webkit-backdrop-filter:blur(20px) saturate(180%);
  border-bottom:1px solid var(--separator);
}
.brand{display:flex;align-items:center;gap:10px}
.brand-logo{width:26px;height:26px;border-radius:8px;background:var(--accent);
  display:grid;place-items:center;color:#fff;font-weight:700;font-size:14px}
.brand-name{font-size:15px;font-weight:600;letter-spacing:.2px}
.brand-sub{font-size:11px;color:var(--label-2);margin-left:2px}
.nav-right{display:flex;align-items:center;gap:10px}
.icon-btn{
  min-width:32px;height:32px;padding:0 10px;border:0;border-radius:9px;cursor:pointer;
  background:var(--fill);color:var(--label);font:500 12px var(--font-sans);
  display:inline-flex;align-items:center;gap:6px;
}
.icon-btn:hover{background:color-mix(in srgb,var(--fill) 150%,var(--label) 4%)}
.icon-btn:active{transform:scale(.97)}
.chip{display:inline-flex;align-items:center;gap:6px;background:var(--bg-tertiary);
  border:1px solid var(--separator);border-radius:999px;padding:5px 12px;font-size:11.5px;color:var(--label-2)}
.chip b{color:var(--label);font-weight:600;font-variant-numeric:tabular-nums}

/* hero */
.hero{padding:26px 0 18px}
.hero h1{font-size:26px;line-height:32px;font-weight:700;letter-spacing:-.4px}
.hero h1 em{font-style:normal;color:var(--accent)}
.lead{color:var(--label-2);font-size:13px;margin-top:8px;max-width:900px;line-height:20px}
.legend{display:flex;gap:18px;margin-top:12px;flex-wrap:wrap}
.legend span{display:inline-flex;align-items:center;gap:7px;color:var(--label-2);font-size:12px}
.swatch{width:9px;height:9px;border-radius:3px;display:inline-block}
.swatch.up{background:var(--up)}.swatch.down{background:var(--down)}

/* segmented */
.segmented{display:inline-flex;padding:2px;gap:2px;background:var(--fill);border-radius:9px}
.segmented button{
  min-height:30px;padding:0 14px;border:0;border-radius:7px;background:transparent;
  color:var(--label);font:500 12.5px var(--font-sans);cursor:pointer;
}
.segmented button[aria-selected="true"],.segmented button.on{
  background:var(--bg-tertiary);box-shadow:0 1px 2px rgba(0,0,0,.12);font-weight:600;
}
.layerbar{display:flex;align-items:center;justify-content:space-between;gap:16px;
  padding:12px 0;margin-bottom:4px;flex-wrap:wrap}
.layer-note{color:var(--label-2);font-size:11.5px}

/* kpi */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px;margin:12px 0 20px}
.kpi{
  position:relative;overflow:hidden;text-align:left;cursor:pointer;color:var(--label);font-family:inherit;
  background:var(--bg);border:1px solid var(--separator);border-radius:var(--radius-card);
  padding:16px;min-height:172px;transition:transform .15s,border-color .15s;
}
.kpi:hover{border-color:var(--accent)}
.kpi:active{transform:scale(.99)}
.kpi.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
.kpi.hero{background:var(--bg-tertiary)}
.rank{position:absolute;top:14px;right:14px;font-size:10px;font-weight:600;color:var(--accent);
  background:color-mix(in srgb,var(--accent) 12%,transparent);border-radius:6px;padding:2px 7px}
.kpi-top{display:flex;align-items:baseline;gap:8px;margin-bottom:12px}
.kpi-name{font-size:15px;font-weight:600}
.kpi-code{font-size:11px;color:var(--label-2);font-variant-numeric:tabular-nums}
.kpi-net{font-size:29px;font-weight:700;letter-spacing:-.6px;font-variant-numeric:tabular-nums;line-height:1.1}
.kpi-label{font-size:10.5px;color:var(--label-2);margin-top:3px}
.meter{height:4px;border-radius:3px;background:var(--down);opacity:.5;overflow:hidden;margin-top:14px}
.meter i{display:block;height:100%;background:var(--up);border-radius:3px;opacity:2}
.kpi-sub{display:flex;gap:16px;margin-top:10px;font-size:11.5px;color:var(--label-2)}
.kpi-sub b{font-weight:600;font-variant-numeric:tabular-nums}
.kpi-foot{display:flex;justify-content:space-between;gap:8px;align-items:center;margin-top:12px;
  padding-top:10px;border-top:1px solid var(--separator);font-size:10.5px;color:var(--label-2)}
.topseat{color:var(--label-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:52%}
.up{color:var(--up)}.down{color:var(--down)}

/* cards */
.card{background:var(--bg);border:1px solid var(--separator);border-radius:var(--radius-card);
  padding:16px;margin-bottom:16px}
.card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;margin-bottom:14px;flex-wrap:wrap}
.card h2{font-size:15px;font-weight:600;display:flex;align-items:center;gap:8px}
.card h2::before{content:"";width:3px;height:14px;border-radius:2px;background:var(--accent)}
.desc{color:var(--label-2);font-size:11.5px;margin-top:4px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
@media(max-width:1100px){.grid2{grid-template-columns:1fr}}
.chart{width:100%}
#c1{height:250px}

/* tabs */
.tabs{display:flex;flex-wrap:wrap;gap:8px}
.tab{background:var(--fill);border:1px solid transparent;color:var(--label);border-radius:9px;
  padding:7px 14px;font-size:12.5px;cursor:pointer;font-family:inherit;min-height:32px}
.tab:hover{border-color:var(--separator)}
.tab.on{background:color-mix(in srgb,var(--accent) 16%,transparent);color:var(--accent);font-weight:600}

/* table */
.tablewrap{max-height:520px;overflow:auto;border-radius:10px;border:1px solid var(--separator)}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th{text-align:left;color:var(--label-2);font-weight:500;padding:10px 12px;
  border-bottom:1px solid var(--separator);position:sticky;top:0;background:var(--bg-secondary);z-index:1}
td{padding:8px 12px;border-bottom:1px solid var(--separator);font-variant-numeric:tabular-nums;color:var(--label-2)}
td.seat{color:var(--label)}td.empty{text-align:center;color:var(--label-2);padding:28px}
tr:hover td{background:color-mix(in srgb,var(--fill) 50%,transparent)}
th:not(:first-child),td:not(:first-child){text-align:right}

/* insight */
.insight{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}
.ins{border:1px solid var(--separator);border-radius:10px;padding:12px 14px;background:var(--bg-secondary)}
.ins b{display:block;font-size:12.5px;margin-bottom:5px;font-weight:600}
.ins p{color:var(--label-2);font-size:11.5px;line-height:1.7}

footer{border-top:1px solid var(--separator);margin-top:24px;padding-top:14px;
  color:var(--label-2);font-size:11px;line-height:1.9}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;
  clip:rect(0 0 0 0);white-space:nowrap;border:0}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<script>__ECHARTS_JS__</script>
</head>
<body>
<div class="wrap">

<header class="navbar">
  <div class="brand">
    <span class="brand-logo" aria-hidden="true">龙</span>
    <span class="brand-name">龙虎榜席位资金看板</span>
    <span class="brand-sub">Dragon-Tiger Capital Flow</span>
  </div>
  <div class="nav-right">
    <span class="chip">窗口 <b>__WINDOW__</b></span>
    <span class="chip">查询时点 <b>__QUERY_TIME__</b></span>
    <button id="themeBtn" class="icon-btn" aria-label="切换外观">◐ 外观</button>
  </div>
</header>

<div class="hero">
  <h1>席位资金流向 <em>全景透视</em></h1>
  <p class="lead">跨交易日按营业部席位聚合买入、卖出与净额。榜单按类型分层：单日榜、三日累计榜、严重异常累计榜各自独立统计，层间不合并，避免累计口径与单日口径重复计算。</p>
  <div class="legend">
    <span><i class="swatch up"></i>红色 = 净买入 / 买入方向</span>
    <span><i class="swatch down"></i>绿色 = 净卖出 / 卖出方向</span>
    <span>单位：万元 · 图表标注自动换算为亿元</span>
  </div>
</div>

<div class="layerbar">
  <div class="segmented seg-layer" role="tablist" aria-label="榜单类型切换">
    <button data-layer="daily" aria-selected="true">单日榜</button>
    <button data-layer="three_day">三日累计榜</button>
    <button data-layer="abnormal">严重异常累计榜</button>
  </div>
  <span class="layer-note" id="layerNote"></span>
</div>

<section class="kpis" id="kpis" aria-label="标的资金概览"></section>

<section class="grid2">
  <div class="card">
    <div class="card-head"><div><h2>标的净额对比</h2><div class="desc">各标的当前榜单类型席位净额合计 · 正值净流入</div></div></div>
    <div id="c1" class="chart" role="img" aria-label="各标的净额对比柱状图"></div>
  </div>
  <div class="card">
    <div class="card-head"><div><h2>席位净额排名</h2><div class="desc" id="subTitle"></div></div></div>
    <div id="c2" class="chart" role="img" aria-label="当前标的席位净额排名柱状图"></div>
  </div>
</section>

<section class="card">
  <div class="card-head">
    <div><h2>席位买卖对比</h2><div class="desc">按成交额排序前 10 席位 · 点击标的可切换</div></div>
    <div class="segmented seg-view" role="tablist" aria-label="视图切换">
      <button class="on" data-mode="chart" aria-selected="true">图表</button>
      <button data-mode="table">明细表</button>
    </div>
  </div>
  <div class="tabs" id="tabs" style="margin-bottom:14px"></div>
  <div id="c3wrap"><div id="c3" class="chart" role="img" aria-label="席位买入卖出对比图" style="height:440px"></div></div>
  <div id="tablewrap" class="tablewrap" style="display:none"><div id="tbody"></div></div>
</section>

<section class="card">
  <div class="card-head"><div><h2>口径说明</h2><div class="desc">分层去重规则 · 结果可复现</div></div></div>
  <div class="insight">
    <div class="ins"><b>① 榜单分层</b><p>每条榜单按类型归入唯一层：单日榜 / 三日累计榜 / 严重异常累计榜。切换上方分段控件分别查看。</p></div>
    <div class="ins"><b>② 层内去重键</b><p>(榜单类型, 披露日, 规范席位名, 方向)。同键多条（如多个机构专用）合并求和；席位名去括号备注与"证券营业部"后缀。</p></div>
    <div class="ins"><b>③ 层间不合并</b><p>累计榜是单日榜的包含口径，跨层相加必然重复计算。因此三层独立聚合，严禁混算。</p></div>
    <div class="ins"><b>④ 累计榜日期</b><p>三日累计榜以披露日为键，不同披露日各自成行，不跨披露日合并；净额 = 买入合计 − 卖出合计。</p></div>
  </div>
</section>

<footer>
数据来源：东方财富龙虎榜（经金融数据接口获取）· 统计窗口 __WINDOW__ · 查询时点 __QUERY_TIME__ · 生成时间 __GENERATED_AT__。<br>
聚合口径：按榜单类型分层，层内以 (榜单类型, 披露日, 规范席位名, 方向) 去重合并，层间不合并；"机构专用"为同名多席位合并值；净额 = 买入 − 卖出。<br>
版面规范：Apple HIG（UI_Design.md V1.0）— 设计 token、浅/深双主题、1440×900 桌面看板、macOS 字号口径。偏差：HIG 的 red/green 语义复用为 A 股红涨绿跌（买入/卖出）。<br>
免责声明：以上内容基于公开数据与量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。投资决策应结合个人风险承受能力独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。
</footer>
</div>
<script>__BIZ_JS__</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="龙虎榜席位资金看板生成器")
    ap.add_argument("--input", required=True, help="aggregate.py 输出的聚合 JSON")
    ap.add_argument("--echarts", required=True, help="echarts.min.js 路径")
    ap.add_argument("--out", required=True, help="输出 HTML 路径")
    ap.add_argument("--window", default="", help="统计窗口显示文本，如 2026-11-25 至 12-01")
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    with open(args.echarts, encoding="utf-8") as f:
        echarts_src = f.read()

    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    biz = BIZ_JS.replace("__DATA_JSON__", data_json)
    html = (HTML
            .replace("__ECHARTS_JS__", echarts_src)
            .replace("__BIZ_JS__", biz)
            .replace("__WINDOW__", data.get("window_label") or args.window or "—")
            .replace("__QUERY_TIME__", data.get("query_time", ""))
            .replace("__GENERATED_AT__", data.get("generated_at", datetime.now().strftime("%Y-%m-%d %H:%M"))))

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(html)
    # 供 node --check 校验的纯业务 JS
    check_path = os.path.join(os.path.dirname(args.out), "_check_biz.js")
    with open(check_path, "w", encoding="utf-8") as f:
        f.write(biz)
    print("written:", args.out, os.path.getsize(args.out), "bytes")


if __name__ == "__main__":
    main()
