"""Запуск из корня репозитория: python3 jet/scripts/jetProcessing.py
Зависимости: numpy, matplotlib, scipy.
"""
from pathlib import Path
import csv
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from scipy.optimize import least_squares
from matplotlib.ticker import ScalarFormatter
from scipy.integrate import trapezoid

root = Path(__file__).resolve().parents[1]
data, plots, tables = [root / p for p in ('data', 'plots', 'tables')]
plots.mkdir(exist_ok=True)
tables.mkdir(exist_ok=True)
rho = 1.2
motor_steps, travel_mm = np.loadtxt(data / 'calibration' / 'motor.txt').T
mm_per_step = np.dot(motor_steps, travel_mm) / np.dot(motor_steps, motor_steps)
axis_mm = 0.0  # Scan starts on axis (confirmed)
sections = [0,20,40,60,80]
colors = ['#1555a4','#b95312','#13816c','#8551a3','#424649']
plt.rcParams.update({'font.size':11, 'axes.spines.top':False, 'axes.spines.right':False,
                     'axes.titlelocation':'left', 'axes.titleweight':'bold', 'pdf.fonttype':42})

def write_table(name, columns, rows):
    with (tables/name).open('w',newline='',encoding='utf-8-sig') as file:
        writer=csv.writer(file, lineterminator='\n')
        writer.writerow(columns)
        writer.writerows(rows)

def figure(title,xlabel,ylabel):
    fig,ax=plt.subplots(figsize=(8,5.1),layout='constrained')
    ax.set(title=title,xlabel=xlabel,ylabel=ylabel)
    ax.grid(alpha=.22)
    return fig,ax

def save(fig,name):
    fig.savefig(plots/(name+'.png'),dpi=180)
    fig.savefig(plots/(name+'.pdf'))
    plt.close(fig)

suffixes=['1','11','111']
ranges=np.array([[59,60],[89,100],[115,131]])
pressure=ranges.mean(axis=1)
cal=[]
for suffix in suffixes:
    a=np.loadtxt(data / 'calibration' / f'test_0mm{suffix}.txt')[:,1]
    cal.append(a[a<500000])
mean=np.array([a.mean() for a in cal])
sd=np.array([a.std(ddof=1) for a in cal])
k = 0.0452  # Lab manual, section 1.4, example calibration
write_table('calibration.csv',['file','n','P_min_Pa','P_max_Pa','P_ref_Pa','mean_ADC','SD_ADC'],
            [(f'test_0mm{s}.txt',len(a),*pr,p,m,sigma) for s,a,pr,p,m,sigma in zip(suffixes,cal,ranges,pressure,mean,sd)])
# Пересчёт сигнала АЦП в давление, скорость и массовый расход.
profiles=[]
points=[]
summary=[]
for z in sections:
    step,adc=np.loadtxt(data / f'test_{z}mm_ходит.txt').T
    good=adc<500000
    step,adc=step[good],adc[good]
    r=step*mm_per_step-axis_mm
    zero=np.median(adc[-5:])
    noise=k*np.std(adc[-5:],ddof=1)
    threshold=max(3,3*noise)
    raw=k*(adc-zero)
    p=np.where(raw>=threshold,raw,0)
    v=np.sqrt(2*p/rho)
    radius_m = r / 1000
    q = 2 * np.pi * rho * trapezoid(radius_m * v, radius_m) * 1000  # г/с
    profiles.append((z,r,p,v,q))
    summary.append((z,zero,threshold,p[0],p.max(),v[0],v.max(),q,q/rho))
    points.extend(zip([z]*len(r),step,r,adc,[zero]*len(r),raw,p,v))
write_table('profiles.csv',['z_mm','step','r_mm','ADC','baseline_ADC','p_before_threshold_Pa','p_Pa','v_m_s'],points)
write_table('results.csv',['z_mm','baseline_ADC','threshold_Pa','p_start_Pa','p_max_Pa','v_start_m_s','v_max_m_s','Qmass_g_s','Qvol_L_s'],summary)
fig,ax=figure('Калибровка датчика давления','Средний отсчёт АЦП','Давление манометра, Па')
# Взвешенная аппроксимация с погрешностями по обеим осям.
# Наклон используется для проверки калибровки. Для расхода принят k из методики.
pivot = mean[0]
sigma_adc = sd / np.sqrt([len(a) for a in cal])
sigma_pressure = np.diff(ranges).ravel() / np.sqrt(12)


def residuals(parameters):
    slope, offset = parameters
    error = pressure - (slope * (mean - pivot) + offset)
    return error / np.hypot(sigma_pressure, slope * sigma_adc)


try:
    from scipy.odr import ODR, Model, RealData
except ImportError:
    # Эквивалентная целевая функция для версий SciPy без модуля odr.
    fit_params = least_squares(residuals, [0.016, 60], ftol=1e-13).x
else:
    observations = RealData(mean - pivot, pressure, sx=sigma_adc, sy=sigma_pressure)
    line = Model(lambda beta, x: beta[0] * x + beta[1])
    fit_params = ODR(observations, line, beta0=[0.016, 60]).run().beta

grid = np.linspace(min(mean)-250,max(mean)+250)
ax.plot(grid,fit_params[0]*(grid-pivot)+fit_params[1],'--',color='#527490',label=f'Взвешенный МНК: k = {fit_params[0]:.5f} Па/отсчёт')
ax.axhline(100,ls=':',color='0.45',label='Номинальная граница +100 Па')
ax.errorbar(mean,pressure,xerr=sd,yerr=(ranges[:,1]-ranges[:,0])/2,fmt='+',ms=10,capsize=4,color='#a43b25',label='Разброс АЦП (SD) и интервал манометра')
ax.xaxis.set_major_formatter(ScalarFormatter(useOffset=False))
ax.legend(); fig.supxlabel('В расчёте профилей: ΔP = 0,0452 (N − Nфон), Па. Коэффициент из примера методички.',fontsize=9)
save(fig,'pressure-calibration')
fig,ax=figure('Перемещение трубки Пито','Шаги двигателя','Перемещение, мм')
ax.plot([0,420],[0,420*mm_per_step],label=f'МНК: r = {mm_per_step:.5f} n, мм')
ax.scatter(motor_steps,travel_mm,marker='+',s=110,color='#a43b25',label='Измеренные перемещения',zorder=4)
ax.legend()
write_table('motor-calibration.csv',['steps','travel_mm','fit_mm'],zip(motor_steps,travel_mm,motor_steps*mm_per_step))
save(fig,'distance-calibration')
for field,name,title,unit in [(2,'pressure','Профили динамического давления','Давление, Па'),(3,'velocity','Профили скорости','Скорость, м/с'),(3,'velocity-outgo','Скорость и массовый расход','Скорость, м/с')]:
    fig,ax=figure(title,'Радиус от принятой оси, мм',unit)
    for profile,color in zip(profiles,colors):
        z,r,p,v,q=profile
        label=f'{z} мм' + (f'   ·   {q:.2f} г/с' if name=='velocity-outgo' else '')
        ax.plot(r,profile[field],'.-',markersize=3,lw=1.3,color=color,label=label)
    ax.legend(title='Сечение'); ax.set_xlim(left=0);ax.set_ylim(bottom=0)
    fig.supxlabel('Измеренная сторона струи. Первый отсчёт снят на оси сопла.',fontsize=9)
    save(fig,name)
q=np.array(summary)[:,7]
slope,intercept=np.polyfit(sections,q,1)
r2=1-np.sum((q-np.polyval([slope,intercept],sections))**2)/np.sum((q-q.mean())**2)
fig,ax=figure('Массовый расход струи','Расстояние от среза сопла, мм','Массовый расход, г/с')
ax.plot(sections,np.polyval([slope,intercept],sections),'--',color='0.5',label=f'МНК: Q = {intercept:.2f} + {slope:.4f} z   (R² = {r2:.2f})')
for z,qi,c in zip(sections,q,colors):
    ax.scatter(z,qi,color=c);ax.annotate(f'{qi:.2f}',(z,qi),xytext=(0,8),ha='center',textcoords='offset points')
ax.margins(x=.08,y=.19);ax.legend(loc='lower right')
fig.supxlabel('Оценка по одной стороне при осевой симметрии и старте на оси.',fontsize=9)
save(fig,'outgo-distance')
print('k, slope, intercept, R²:',k,slope,intercept,r2)
print(np.array(summary))
