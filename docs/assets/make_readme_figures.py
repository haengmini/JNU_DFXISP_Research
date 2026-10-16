"""Paper-style overview figure for DFXISP and a label-only result chart (no explanatory sentences in either).
  python make_readme_figures.py <repo_root>
Writes <repo_root>/docs/assets/overview_architecture.(png|pdf|svg) and summary_accuracy.(png|pdf).
Chart numbers are read from docs/experiments/2026-10-v2-board/results/final_live_comparison/comparison.csv.
Architecture content follows hw/docs/NormalISP.md and hw/docs/LowlightISP.md (stage order), hw/docs/checker.md, and the Vivado
block design (AMD DFX Controller, DFX Decoupler, AXI interconnect). Nothing in the architecture figure is a measurement.
Optional Korean font: set DFXISP_FONT to a .ttf path.
"""
import csv,os,sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch,Rectangle
from matplotlib import font_manager
if os.environ.get('DFXISP_FONT') and Path(os.environ['DFXISP_FONT']).exists():font_manager.fontManager.addfont(os.environ['DFXISP_FONT'])
plt.rcParams.update({'font.family':['Noto Sans KR','NanumGothic','DejaVu Sans'],'axes.unicode_minus':False,'svg.fonttype':'none','pdf.fonttype':42})
R=Path(sys.argv[1]);A=R/'docs/assets';A.mkdir(parents=True,exist_ok=True)
INK='#1a1a1a';GRAYF='#eceff3';GRAYE='#6b7785';BLUE='#4c72b0';ORANGE='#dd8452';GREEN='#3f9a57';BUS='#cfd6de'

# ---------------- Overview (paper-style architecture) ----------------
fig,ax=plt.subplots(figsize=(15,6.9));ax.set_xlim(0,30);ax.set_ylim(-0.6,13.3);ax.axis('off')
def blk(x,y,w,h,txt,fc='white',ec=INK,fs=11,lw=1.6,tc=INK,bold=False):
    ax.add_patch(Rectangle((x,y),w,h,fc=fc,ec=ec,lw=lw,zorder=2))
    if txt:ax.text(x+w/2,y+h/2,txt,ha='center',va='center',fontsize=fs,color=tc,fontweight='bold' if bold else 'normal',linespacing=1.3,zorder=3)
def arr(p,q,c=INK,lw=1.8,ls='-',both=False):
    ax.add_patch(FancyArrowPatch(p,q,arrowstyle='<|-|>' if both else '-|>',mutation_scale=15,lw=lw,color=c,ls=ls,zorder=5,shrinkA=0,shrinkB=0))
def line(xs,ys,c=INK,lw=1.8):ax.plot(xs,ys,color=c,lw=lw,zorder=4,solid_capstyle='butt')
# processing system and memory (outside the PL)
blk(0.3,6.3,4.9,2.6,'ARM Cortex-A53\n(PS, Linux)',GRAYF,GRAYE,12)
blk(0.3,0.5,4.9,2.2,'DDR4\n(RAW 입력 / RGB 출력)',GRAYF,GRAYE,12)
arr((2.75,6.3),(2.75,2.7),both=True)
# programmable logic
ax.add_patch(Rectangle((7.2,0.3),22.3,12.1,fc='none',ec=INK,lw=2.2,zorder=1))
ax.text(7.7,11.85,'Programmable Logic (ZCU104)',fontsize=12.5,fontweight='bold',va='center')
# AXI interconnect bar
blk(7.7,0.8,21.3,1.1,'AXI Interconnect',BUS,GRAYE,11.5,bold=True)
arr((5.2,1.1),(7.65,1.1),both=True)                       # DDR <-> bus
line([5.2,6.55],[7.6,7.6]);line([6.55,6.55],[7.6,1.65]);arr((6.55,1.65),(7.65,1.65))   # PS control -> bus
# static region
ax.add_patch(Rectangle((7.8,3.1),9.7,7.9,fc='#f6f7f9',ec=GRAYE,lw=1.6,ls='--',zorder=1))
ax.text(12.65,10.5,'Static Region',fontsize=12.5,fontweight='bold',ha='center',va='center',color='#333')
blk(8.1,5.6,2.6,3.2,'DPU\n(INT8 검출기)',fs=10.5)
blk(11.4,5.6,2.6,3.2,'Scene\nChecker\n(조도 판정)',fs=10.5)
blk(14.7,5.6,2.6,3.2,'AMD DFX\nController',fs=10.5)
for cx in (9.4,12.7,16.0):arr((cx,5.6),(cx,1.95),both=True)  # blocks <-> bus
arr((14.0,7.2),(14.65,7.2),c=GREEN,lw=2.2)                # checker -> controller
# decoupler between static and RP
blk(17.7,3.1,1.3,7.9,'',fc='#c7cdd6',ec=INK,lw=1.6)
ax.text(18.35,5.3,'DFX Decoupler',rotation=90,ha='center',va='center',fontsize=10.5,zorder=3)
line([16.0,16.0],[8.8,9.9],c=GREEN,lw=2.2);arr((16.0,9.9),(19.35,9.9),c=GREEN,lw=2.2,ls='--')        # controller -> RP (partial reconfiguration)
# reconfigurable partition
ax.add_patch(Rectangle((19.0,3.1),10.2,7.9,fc='white',ec=INK,lw=2,zorder=1))
ax.text(24.1,10.5,'Reconfigurable Partition (ISP)',fontsize=12.5,fontweight='bold',ha='center',va='center')
blk(19.4,6.7,9.4,3.0,'',fc='#e8f0fa',ec=BLUE,lw=2)
ax.text(24.1,9.1,'RM_NORMAL',fontsize=12,fontweight='bold',ha='center',va='center',color=BLUE,zorder=3)
ax.text(24.1,7.75,'BLC → Gain → Demosaic\n→ AWB → CCM → Gamma',fontsize=10.5,ha='center',va='center',zorder=3,linespacing=1.4)
blk(19.4,3.4,9.4,2.7,'',fc='#fcefe4',ec=ORANGE,lw=2)
ax.text(24.1,5.65,'RM_LOW_LIGHT',fontsize=12,fontweight='bold',ha='center',va='center',color=ORANGE,zorder=3)
ax.text(24.1,4.35,'2×2 Binning → BLC → Gain\n→ CCM → Gamma',fontsize=10.5,ha='center',va='center',zorder=3,linespacing=1.4)
arr((24.1,3.1),(24.1,1.95),both=True)                    # RP <-> bus
# legend (labels only)
arr((7.7,-0.3),(8.7,-0.3));ax.text(8.9,-0.3,'AXI 데이터 및 제어',fontsize=10.5,va='center')
arr((13.2,-0.3),(14.2,-0.3),c=GREEN,lw=2.2);ax.text(14.4,-0.3,'조도 판정 결과',fontsize=10.5,va='center')
arr((18.6,-0.3),(19.6,-0.3),c=GREEN,lw=2.2,ls='--');ax.text(19.8,-0.3,'부분 재구성',fontsize=10.5,va='center')
fig.suptitle('DFXISP 시스템 구조',fontsize=17,fontweight='bold',y=0.97)
for ext in ('png','pdf','svg'):fig.savefig(A/f'overview_architecture.{ext}',dpi=220,bbox_inches='tight',facecolor='white')
plt.close(fig)

# ---------------- Result chart: title, names, numbers only ----------------
rows=list(csv.DictReader((R/'docs/experiments/2026-10-v2-board/results/final_live_comparison/comparison.csv').open()))
fig,axs=plt.subplots(1,2,figsize=(14,5.2),sharey=True)
for ax,model in zip(axs,('YOLOv8n','SSD-MobileNet')):
    for i,(s,l) in enumerate([('day','주간'),('night','야간'),('mixed','혼합')]):
        r=next(x for x in rows if x['model']==model and x['subset']==s and x['mode']=='dfx_live');b,m=float(r['baseline']),float(r['mean'])
        ax.bar(i-.2,b,.38,color='#8795a4',edgecolor='black',lw=.8,hatch='//',zorder=3,label='기준 모델' if i==0 else None)
        ax.bar(i+.2,m,.38,color='#3986c1',edgecolor='black',lw=.8,zorder=3,label='균형학습 모델' if i==0 else None)
        ax.text(i-.2,b+.012,f'{b:.3f}',ha='center',fontsize=11);ax.text(i+.2,m+.012,f'{m:.3f}',ha='center',fontsize=11)
    ax.set_xticks(range(3),['주간','야간','혼합'],fontsize=12);ax.set_ylim(0,.8);ax.set_title(model,fontsize=15,pad=10);ax.grid(axis='y',color='#e2e2e2',zorder=0);ax.spines[['top','right']].set_visible(False)
axs[0].set_ylabel('mAP50-95 (DFX live)',fontsize=12);axs[0].legend(loc='upper right',frameon=False,fontsize=11)
fig.suptitle('보드 실측 정확도',fontsize=16,fontweight='bold',y=1.0)
fig.tight_layout();fig.savefig(A/'summary_accuracy.png',dpi=200,bbox_inches='tight',facecolor='white');fig.savefig(A/'summary_accuracy.pdf',bbox_inches='tight');plt.close(fig)
print('ok',A)
