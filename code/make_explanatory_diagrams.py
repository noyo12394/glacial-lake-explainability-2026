"""Vector diagrams for readers new to the lake study; counts come from saved records."""
from pathlib import Path
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, FancyBboxPatch, Rectangle, FancyArrowPatch, Circle

R = Path(__file__).resolve().parents[1]
REPORT = Path(os.environ.get('LAKE_REPORT_DIR', str(R / 'report')))
O = REPORT / 'figures'
O.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9,
                     'pdf.fonttype': 42, 'savefig.bbox': 'tight'})
INK = '#20343e'
TEAL = '#14697c'
BLUE = '#bee2ef'
RUST = '#b44c34'

def arrow(ax, start, end, color=INK, **kw):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle='-|>', mutation_scale=10,
                                lw=1.1, color=color, **kw))

def label(ax, x, y, text, size=8, **kw):
    ax.text(x, y, text, fontsize=size, color=INK, **kw)

# A conceptual cross-section, deliberately not drawn from either study lake.
fig, ax = plt.subplots(figsize=(3.65, 2.18))
ax.set(xlim=(0, 10), ylim=(0, 6.0)); ax.axis('off')
ax.add_patch(Polygon([(0,.65),(0,2.9),(1.25,5.2),(2.5,3.75),(3.0,3.1),
                      (3.8,2.0),(6.0,1.95),(6.55,2.85),(7.15,1.5),(10,.7)],
                     facecolor='#d8d6cf', edgecolor='#8c928d', lw=.8))
ax.add_patch(Polygon([(1.26,5.2),(1.62,4.37),(2.5,3.75),(3.0,3.1),(3.8,2.0),
                      (3.30,2.65),(2.52,3.05),(1.95,3.65),(.89,4.52)],
                     facecolor='#d8eef5', edgecolor='#6598ac', lw=.8))
ax.add_patch(Polygon([(3.45,2.56),(6.18,2.56),(6.0,1.95),(3.8,2.0)],
                     facecolor='#4cabc9', edgecolor=TEAL, lw=.8))
ax.add_patch(Polygon([(5.87,1.95),(6.55,2.85),(7.15,1.5)],
                     facecolor='#b4a18c', edgecolor='#7c7166', lw=.8))
ax.add_patch(Polygon([(4.30,4.0),(4.43,4.25),(4.62,4.05),(4.58,3.8)],
                     facecolor='#8d9699', edgecolor=INK, lw=.5))
arrow(ax, (4.7,3.85), (5.1,2.65), RUST, connectionstyle='arc3,rad=-.15')
arrow(ax, (6.75,2.3), (9.6,1.05), TEAL, connectionstyle='arc3,rad=.12', linestyle='--')
for x,y in [(8.35,.98),(9.0,.81)]:
    ax.add_patch(Rectangle((x,y),.32,.30,facecolor='#f4e9cf',edgecolor=INK,lw=.5))
    ax.add_patch(Polygon([(x-.05,y+.30),(x+.16,y+.52),(x+.37,y+.30)],
                         facecolor='#ad7059',edgecolor=INK,lw=.5))
label(ax,.12,5.75,'Glacier',weight='bold')
ax.plot([1.20,1.8],[5.5,4.5],color=INK,lw=.6)
label(ax,4.35,5.5,'Rock or ice\ncan fall into water',size=7.5,ha='center')
ax.plot([4.5,4.48],[4.6,4.25],color=RUST,lw=.7)
label(ax,4.55,1.16,'Lake stores\nwater',ha='center',weight='bold')
ax.plot([4.55,4.55],[1.85,2.23],color=INK,lw=.6)
label(ax,6.45,4.2,'Moraine dam',ha='center',weight='bold')
ax.plot([6.46,6.55],[3.85,2.92],color=INK,lw=.6)
label(ax,7.72,2.5,'Possible rapid\nwater release',size=7.3,ha='center')
label(ax,8.3,.05,'Downstream\npeople and infrastructure',size=7.4,ha='center')
fig.savefig(O/'glof_context.pdf',pad_inches=.03); plt.close(fig)

# The study's data, model, explanation, stakeholder and decision roles.
fig, ax = plt.subplots(figsize=(7.25, 2.08))
ax.set(xlim=(0, 12), ylim=(0, 3.3)); ax.axis('off')
xs = [.03, 3.08, 6.13, 9.18]
headers = ['DATA', 'MODEL', 'EXPLANATIONS', 'REVIEW DECISION']
texts = [
    '891 lake records\n7 inputs per lake\n32 listed lakes\n859 unlisted lakes',
    'Random Forest\n100 trees vote\n\nFlag / unflagged',
    'Surrogate\nInput shuffling\nTwo-lake comparison\nCheck forest outputs',
    'Hydrology / flood\nresearcher\nReview evidence\nSelect next lake',
]
for i, (x, head, body) in enumerate(zip(xs, headers, texts)):
    ax.add_patch(FancyBboxPatch((x,.85),2.75,2.1,boxstyle='round,pad=.025,rounding_size=.08',
                                linewidth=.9,edgecolor=TEAL if i<3 else '#8d623d',
                                facecolor='#edf5f8' if i<3 else '#fbf3e7'))
    label(ax,x+.12,2.65,head,size=8.5,weight='bold')
    label(ax,x+.12,2.26,body,size=8.1,va='top',linespacing=1.55)
    if i<3: arrow(ax,(x+2.80,1.9),(xs[i+1]-.06,1.9),TEAL)
label(ax,0,3.15,'The earlier ICIMOD list supplies the target; satellite, terrain and climate data supply inputs.',size=8.7)
label(ax,6,.36,'Three spatial rounds: fit on separated training lakes; test each held-out lake once.',
      size=8.7,ha='center',weight='bold')
label(ax,6,.03,'The final inspection workflow is proposed. Improved human understanding has not yet been measured.',
      size=8.1,ha='center')
fig.savefig(O/'study_pipeline.pdf',pad_inches=.03); plt.close(fig)

# Two evaluations with different reference answers. Never label unlisted as safe.
metrics = pd.read_csv(R/'results/gee/pooled_metrics.csv')
base = metrics.loc[metrics.study=='base']
screen = base.loc[base.prediction=='rf_original'].iloc[0]
fidelity = base.loc[base.prediction=='rf_surrogate'].iloc[0]
fig, axs = plt.subplots(1,2,figsize=(7.25,2.88),gridspec_kw={'wspace':.20})
specs = [
    (screen, 'A. Does the forest match the list?',
     ['Forest\nflag','Forest\nunflagged'], ['Listed lakes\n(32)','Unlisted lakes\n(859)'],
     [['listed lakes\nfound','listed lakes\nmissed'],
      ['unlisted\nflagged','unlisted\nunflagged']],
     f'Balanced accuracy: {screen.balanced_agreement*100:.1f}%'),
    (fidelity, 'B. Does the surrogate match the forest?',
     ['Surrogate\nflag','Surrogate\nunflagged'], ['Forest flag\n(62)','Forest unflagged\n(829)'],
     [['forest flags\nreproduced','forest flags\nmissed'],
      ['extra\nflags','unflagged\nreproduced']],
     f'Balanced fidelity: {fidelity.balanced_agreement*100:.1f}%\nFlag fidelity: {fidelity.agreement_on_target_1*100:.1f}%'),
]
for ax, (row,title,cols,rows,cell_labels,bottom) in zip(axs,specs):
    ax.set(xlim=(-.94,2.0),ylim=(-.70,2.85));ax.axis('off')
    label(ax,-.94,2.73,title,size=9.4,weight='bold')
    counts=[[int(row.tp),int(row.fn)],[int(row.fp),int(row.tn)]]
    for col in range(2):label(ax,col+.5,2.28,cols[col],size=8,ha='center',va='center')
    for r in range(2):
        y=1-r
        label(ax,-.08,y+.5,rows[r],size=7.9,ha='right',va='center')
        for c in range(2):
            color='#e5f1ef' if r==c else '#f8e7df'
            ax.add_patch(Rectangle((c+.02,y+.02),.96,.96,facecolor=color,edgecolor='white',lw=1))
            label(ax,c+.5,y+.69,str(counts[r][c]),size=18,weight='bold',ha='center')
            label(ax,c+.5,y+.27,cell_labels[r][c],size=7.6,ha='center',va='center')
    label(ax,-.94,-.31,bottom,size=8.2,weight='bold',va='top',linespacing=1.4)
fig.savefig(O/'two_checks.pdf',pad_inches=.03);plt.close(fig)
print('Created glof_context.pdf, study_pipeline.pdf and two_checks.pdf from verified counts.')
