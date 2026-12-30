"""Generate four vector heat maps for reading and printing."""
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
import numpy as np

from auto_cost_coint.market_map import GROUPS

OEM = ["General Motors", "Ford", "Stellantis", "Toyota", "Honda", "Tesla", "Ferrari",
       "Volkswagen", "Mercedes-Benz", "BMW", "Renault", "Volvo Cars", "Hyundai",
       "Kia", "Nissan", "Suzuki", "Mazda", "Subaru", "Maruti Suzuki", "Geely",
       "BYD", "NIO", "XPeng", "Li Auto", "Rivian", "Lucid"]
SUPPLIERS = ["Lear", "Magna", "BorgWarner", "Autoliv", "Aptiv", "Goodyear", "Gentex",
             "Adient", "Visteon", "Dana", "Allison", "Gentherm", "Dorman", "Mobileye",
             "Denso", "Aisin", "Continental", "Valeo", "Forvia"]


def print_maps(out, panels):
    navy = "#172d40"
    with PdfPages(out / "oem_suppliers.pdf", metadata={"Title": "Automakers and suppliers"}) as pdf:
        for i, (period, df) in enumerate(panels.items()):
            start = "2015" if period == "history" else "2023"
            for j, col in enumerate(["corr", "pair_p"]):
                fig = Figure(figsize=(15, 11))
                ax = fig.add_axes([.155, .095, .824, .674])
                arr = df.pivot(index="a", columns="b", values=col).loc[
                    GROUPS["OEM"], GROUPS["Supplier"]].values
                if j == 0:
                    bounds = [-.3, -.1, .1, .3, .5, .7]
                    colors = ["#ae4725","#f6c6a7","#e7ecf1","#cce7e4","#8bcac1","#267c79","#064e53"]
                    labels = ["< −.30", "−.30 to −.10", "−.10 to .10", ".10 to .30", ".30 to .50", ".50 to .70", "≥ .70"]
                    title = "Daily return correlation"
                    sub = "Higher values indicate stronger co-movement. All equity prices are in USD."
                    foot = "Pearson correlation of log returns on common trading dates. Exchange hours and local holidays differ."
                else:
                    bounds = [.001, .01, .05, .1]
                    colors = ["#382061","#66439a","#ad90d4","#dbcfec","#edf0f3"]
                    labels = ["< .001", ".001 to .01", ".01 to .05", ".05 to .10", "≥ .10"]
                    title = "Cointegration screen"
                    sub = "Lower p-values indicate stronger evidence of a stationary spread. No cell cleared a 5% global false discovery rate."
                    foot = "Pair p = twice the smaller directional Engle–Granger p-value, capped at 1. Color uses unrounded values. The 2,850-pair correction is separate."
                fig.text(.024,.952,title,fontsize=22,weight="bold",color=navy)
                fig.text(.976,.956,f"FROM {start}   /   THROUGH 24 DEC 2026",ha="right",fontsize=11,color=navy,weight="bold")
                fig.text(.024,.918,sub,fontsize=12,color=navy)
                for k, label in enumerate(labels):
                    x = .024 + k*.133
                    fig.add_artist(Rectangle((x,.879),.018,.016,transform=fig.transFigure,color=colors[k]))
                    fig.text(x+.024,.88,label,fontsize=10,color=navy)
                for (r,c), v in np.ndenumerate(arr):
                    k = int(np.searchsorted(bounds, v, side="right"))
                    ink = "white" if (k < 2 if j else k == 0 or k >= 5) else navy
                    ax.add_patch(Rectangle((c-.5,r-.5),1,1,fc=colors[k],ec="white",lw=.8))
                    label = (f"{v:.2f}" if not j else ("<.001" if v < .001 else f"{v:.3f}"))
                    ax.text(c,r,label,ha="center",va="center",fontsize=9,color=ink)
                ax.set_xlim(-.5,len(SUPPLIERS)-.5)
                ax.set_ylim(len(OEM)-.5,-.5)
                ax.set_xticks(range(len(SUPPLIERS)), SUPPLIERS, rotation=47, ha="left",rotation_mode="anchor")
                ax.set_yticks(range(len(OEM)),OEM)
                ax.xaxis.tick_top()
                ax.tick_params(length=0,labelsize=10,pad=6,colors=navy)
                for spine in ax.spines.values():
                    spine.set_visible(False)
                fig.text(.024,.047,foot,fontsize=10,color=navy)
                fig.text(.024,.023,"Yahoo Finance adjusted closes. Samples begin when both series are available. Cells do not establish a customer contract.",fontsize=9,color="#435f71")
                fig.text(.976,.023,f"{2*i+j+1} / 4",ha="right",fontsize=10,color=navy)
                pdf.savefig(fig)
