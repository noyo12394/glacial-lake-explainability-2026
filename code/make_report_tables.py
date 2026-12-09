from pathlib import Path
import json
import os
import pandas as pd

R=Path(__file__).resolve().parents[1]
REPORT=Path(os.environ.get('LAKE_REPORT_DIR',str(R/'report')))
O=REPORT/'tables';O.mkdir(parents=True,exist_ok=True)
M=pd.read_csv(R/'results/gee/pooled_metrics.csv')
def get(study,model):return M.loc[(M.study==study)&(M.prediction==model)].iloc[0]
def pc(v):return f'{100*v:.1f}'
def table(name,rows):
    (O/name).write_text('\n'.join(' & '.join(row)+r' \\' for row in rows)+'\n\\bottomrule\n')
names=[('CART classifier','cart_all'),('Area-only CART','cart_area'),('Area stump','cart_area_stump'),
       ('Forest','rf_original'),('Area-only forest','rf_area'),('Always unflagged','all_unlisted')]
rows=[]
for label,model in names:
    r=get('base',model);rows.append([label,f'{r.tp:.0f}/32',f'{r.tp+r.fp:.0f}',pc(r.balanced_agreement)])
table('screening_rows.tex',rows)
rows=[]
for label,model in [('Area-only forest','rf_area'),('Forest (seven inputs)','rf_original'),('Growth forest','rf_growth')]:
    r=get('growth',model);rows.append([label,f'{r.tp:.0f}/32',f'{r.tp+r.fp:.0f}',pc(r.balanced_agreement)])
table('growth_rows.tex',rows)
rows=[]
for study,label in [('base','All lakes (891)'),('growth','Paired years (875)'),('size_002',r'Area $\geq$0.02 (705)')]:
    r=get(study,'rf_surrogate');rows.append([label,pc(r.agreement),pc(r.balanced_agreement),pc(r.agreement_on_target_1)])
table('fidelity_rows.tex',rows)
S=pd.read_csv(R/'results/gee/shift_summary.csv')
table('shift_rows.tex',[[{'air_plus_1C':r'Air +1$^{\circ}$C','rain_plus_10pct':'Rain +10\%','combined':'Both'}[r['shift']],
                       f"{int(r.flips)}",pc(r.balanced_agreement),pc(r.flag_agreement)] for _,r in S.iterrows()])
case=json.loads((R/'results/gee/selected_case.json').read_text())
fields=[('Area (km$^2$)','area_km2',3),('Elevation (m)','elevation_m',1),
        ('Surrounding slope ($^{\circ}$)','surround_slope_deg',2),('Air temperature ($^{\circ}$C)','warm_temp_c',2),
        ('Precipitation (mm/year)','annual_precip_mm',1),('Surface temperature ($^{\circ}$C)','modis_lst_c',2),
        ('Snow frequency','modis_snow_freq',3)]
table('case_rows.tex',[[label,f"{case['A_'+f]:.{n}f}",f"{case['B_'+f]:.{n}f}"] for label,f,n in fields]+
      [['Forest decision','Flag','Unflagged'],['Surrogate decision','Unflagged','Unflagged'],
       ['List membership','Unlisted','Unlisted']])
rf=get('base','rf_original');s=get('base','rf_surrogate')
macros={'RFBA':pc(rf.balanced_agreement),'RFRecall':pc(rf.agreement_on_target_1),
        'FidelityBA':pc(s.balanced_agreement),'FidelityFlags':pc(s.agreement_on_target_1),
        'FidelityOverall':pc(s.agreement),'HOneDelta':f"{100*(get('base','cart_all').balanced_agreement-get('base','cart_area').balanced_agreement):.2f}",
        'GrowthDelta':f"{100*(get('growth','rf_growth').balanced_agreement-get('growth','rf_original').balanced_agreement):.2f}"}
(O/'numbers.tex').write_text('\n'.join('\\newcommand{\\'+k+'}{'+v+'}' for k,v in macros.items())+'\n')
print('Generated report tables from verified per-lake counts.')
