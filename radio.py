import asyncio
import atexit
import concurrent.futures
import base64
import hashlib
import json
import signal
import os
import subprocess
import socket
import shutil
import random
import re
import threading
import time
import traceback
import urllib.parse
import zlib
# Linux desktop: request the full Flet client so the Audio extension is available.
os.environ.setdefault("FLET_DESKTOP_FLAVOR", "full")
from collections import defaultdict
from pathlib import Path

import flet as ft
import requests

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "radio_data"
RECORDINGS_DIR = APP_DIR / "recordings"
FAVORITES_FILE = DATA_DIR / "favorites.json"
PLAYLIST_FILE = DATA_DIR / "playlist.json"
CATALOG_CACHE_FILE = DATA_DIR / "stations_cache.json"
CUSTOM_PLAYLISTS_FILE = DATA_DIR / "custom_playlists.json"

# The first tab lists Radio Browser countries (folders with stations). Set to
# True to also show the old custom M3U playlists and their settings button.
SHOW_CUSTOM_PLAYLISTS = False


# Built-in default station list. It is unpacked only when the user has no saved
# custom_playlists.json yet; later edits/deletions are respected.
EMBEDDED_DEFAULT_PLAYLIST_B85 = (
    'c-'
    'q{(>2l*%mM;3go&xQTa;4)K^FY8A8F@9Pl&L8tr7}|;6$}vABq4$T6Cfy2aeh?UHN|mv+3m8ss$J!B**%=T(YL$PF1wxOF`}P<dW'
    'G{OcdZSO1ZRqXr0kO!l1N}<+Sq&THGJz^f4TPfa9e)(y}#VsT6(gzd2smJuID-'
    ')VFJ^3{MVTMhX)6nOFPVV6gn1ji*Dr_BxpGfXZiJ4zW0}Kg3X=v*I1FM1b)<Dn@-'
    'auw_oZWxQ|CLEHixMORqAWKX%^kyxaM0=MPNh9r*Y`=RdwzZ8jU>Ydr5*#4^JsOAl+AUfbj>+iN*C@wp)4`<t`e!0P%o12^#e;wP'
    'OiJI^kD!59L2@w47N*yTEFJE3I=T-'
    '6Voj#r7#0oRW=8yaVtRwI22%~pkV{fdA4rQTWmz^`~d!NbfjB+ZbwN!g6tChzcNvsDyD<qUqfhF5v%@_qPj=i7@PcfRfXXXhLE{W'
    '$|)o^?L!Jnwu<pCf$(Ll5zqE(k*0lNsM)azXfb@y5kZXm37;Tj_k*`5eA{(|O*#71s%y#Di;xzE=t9i;UQMLuN%u&vXy(;FT_3?>'
    'uKZ|JeCGbL)t}qcZE;uXL}Rj3=&DX$G}{q13{r<$4irqbM3ut<(r-'
    'ywGwTkBb_vZ`vWgLdWtw4t~9~&<N}{TV2{&SsNUD<vMhgZF&|N9fAFQ$uPVlaE755B-'
    'Ic^Sym0Hpk(UP?!@>O`t@_1AWY{Y`u~sJPHjXbK^7!V6vW<m3Y!5j>wF{ddAKQFQ+QEP?lk=x@otm$J%K!4a(112_m9K}&eqDkYU'
    '!?p-!~tgZ;Ct4J%fWr4Qpjn+dO#~Z68*m?UM(})=5p-'
    'bWR=n@s4ZN*S+IMs<3(DJBN=9&3tqgJ~=vV?Hnkln=92P+lOm~&9$>e$vaXuH!8}Gt4lkpVa4*EXuGSM(e_HMvM(K-'
    'n37>_oo}9QA1>j~+2-'
    '1D!>S+EOL7&qSK3=AOL&8#`DnlVM5<Oxb=57=`&turRyM;;Z(p_U9u4lR@Ayw1snPMHQ#{rs8}P6vYtr`WLv`omfw+BmY;aqic)E'
    '5^w>CD;?-$oh?Ksfy=_U-xwy<v;RF8}IAKpJIYlrm*OF7Mn_3gQ*L8dFd-T4%*_ibMUK|2`WAU|dJ)cHN^!U6SZ=UM-'
    'Ll!4LHf;pH?7^Ni8pHVh_+xZfj?nhzhm>#q5Tea@B1Nh9feAhF%rr+S93Ei8MDEvJvC~v{FZ^iAm&9+&aLmJhw-DGLBz#V;l@j5O'
    'L_#z4d={-'
    'DY27W;pvnEJtcPC0^4sIl`F8LSu_zk?9Z#&=ME1?G+R80>SgYIov@z*i8rHI{~lBx~g)u51u^Hig{AAp=LwRyAAa0%P=Bdf|%LA}'
    '^I`|q8vab&0FlIyfUEcY&y3}6xx*C!*Z>gY1!a3W`ctZX__opXF%E%S!OOBSyXQ4=*)lM0et5M|veS+Z1+%LT2VOSY<&4PG>~Gx+'
    'JPJ&QfkN1g9*dce=0$14wEZ^;(9dYhg?Qt)VAlQe1i<I&bN&#9R702t;AEs*K)^FFE)oj>)ZN6GhV@iC+0MKkzp(rgt}JikSP!vN'
    'RVxZ$nsJ(<~fz(AJ-'
    '#Ak4VE;~&=>`m;`(^Jk)4s6l`>C+FMi>*49Dp!}I={<<&BIPpY2Nk~TxFqD4qh{0hiit2Qo>rYES@7Mb=VIp*Sl_>3E`APwzUh1c'
    '67<IxZ(e3bvJpHLd<cj=W^yj@%HQjJ48OrF_$ROqK1N}&cDTRGY-}D5$gi~Y#_v-'
    '_0(NKJIWuE*s$9=WFl={E*_90V>S85m@N&H`v*%3|#-b~eYT2DRxFC+)n#9>=(}b4>0~xQ>y=t*;I$myC2Xkv_Y2}p>n{KiW4jN-'
    'o&STN*TO_D+z&L*nH<T>J@${KvEe?Wn-'
    '!qf7SkklJ)^6aK&D8oK8VaX!qAGEcqQ|Sppu`$GgyF=N*`UT`F5@@ewPH2`=m==C76pDhOp}Wi3{I3lgEKfukX|zcLFO~P99VT=N'
    'WM;G`In>iJ_xqKq2a?WuynFqGv0M*mcagw>fHxxCf~W}93M;IP1i5F{%NMC`?NRwFMitjdSOFUQ)b(t^ztX>`FU)QCc+}jX<Tf2A'
    'St3cNC?wq?!i@huj-^+7e|%@QBh@$cTT#JZ<>DAyLnO2P@Ui$mv`!Bh4hT+yp*=z!ASeX#V=u9`#dET1{64W1E=SlN1A-'
    'IN=onw@{&BCp+~8&t0a1q%(Y_wK|JAY6PD0SSNshQxy~1Oxsl0q-XiC=$<>MNpnchMobmCF<WDiH^JP%n!pCne-n{r(-'
    '!=88ZXd*hL*(d50=w4>_#$E_MozZhw*&9{wee<Que*YP1pyP*oRh$>jW}BRyAnUkY|Rb&nhl#G7uNk|;LzEbe1uQV#6b@BmT-'
    'o$cCo=eV(-'
    'tj=1zYSkDT^8BAYhy0d)DNLobFgL{4OG!IJP{=aZg<B=t(zD2==a&u{qzc8oDfM;1z|9l|toTYSqQr+f&Ca^3=R(6okc)HDGl1Fz'
    'ka_+eMhq;4ts=$g%zlWFpAZ0<1|yL-(3((2}J?{ZDAImsxJ3VgL1%+-'
    'TetY*+&IyGC9)C^Hl`Pt@CDPH<=dZB*{ukZ`dOJEwMrx0FbxGN2zpk}l$cgX2#&$1kpkgyz`QXQ-'
    '}_%q4H55Wj{9i9rE7wCuk2yMU4mlv<I)I(2qbv{9}uk$BH6a>yd_tmd2em<nLunm|-=<G;~k!0IUfyntZu0-'
    '#z<eyQq*r``|mlt`%P$iLTi3<*`#J5L#lj(OSoqEw(974jjFabn0>Eh}4OROr+)%ceAqDRh}v4(Od3f$YthOlWi9gC-'
    '{E04!>nnBEhNfvyL&c9v!EaiCdd@~GM9Ckd|Xyy8A@MdIXuG@$1_Mk(ddpXdjx%8qF#u`A_h?<^L%TE+`CHg^pVi4-'
    'z!~#EFl3ro>uEVd}0LFOu%Jt~~Yo1f7<I7^u54~+xK;45cD^<sJ{iyl9zRZIoNw+Z<qR3Qp4Uy5_cy{q~n2~SweZ*<cI72PX@RFY'
    '5?A9s0nIBU%=`9*W8}a}S>aBGXUddqab-aWQTQJ)}2Sq0qj4wD*6V|`50V5GsMLsAKDg{nS35Fs(t&dLUGhCq-'
    '^=YD#@d;H!`wB5!h6V8r8V_gI%)05E6PxP%RX3!|GcO6UDya%@o;jwV@D0~&<8z~~r{@*pez)_x&VQhu_8W9=!L9zT^RJzM8Z;2J'
    'K}T!XFePWIBI&w5y~FXYS+~kne81w7C?rAB<y6{w!tQC|<dAIm?!AMe#G2x&rumQdo;H^@_V&v6%4fy)#z{q1p9beAXQxYnzq)sF'
    'Xm2kq-CJGro~*1dEh^KPSdiu++OAqJIjja|SY@^en7u=)Nuj`rB4{Rp$ls{ywBnku;8|dn?}4!NC;4eKga2WEp(A4`bYx5m9T{Uo'
    'N24#Z1tKiq>W-V;+4(-q_^&(Pfeaha-QuRn6>y?wcO$LstnJ@@!fhS(!;0S<^v^jy0Y#_M23<d%zlj8GxOurXU+OL$FU?`-'
    'B@0FNC+`ozRbn=$P7*=S=p{_~6h4GU#c_zs=j(%Ob=^5@cA+dH-!Q?%_A@zff<%|3yO@ga+QfsCn03EV^}YTS2-'
    'tJq^_#wf`|5sqG(f@+Hy8sJ$`)UKuk&kITRw!9<ae;XeAK<SSk}hlkgb!7+3;cf^;hohmg!Ry^deX<InbY@piP(Pal-'
    '75c=@TiMNi3W(F;J6Ewf1&(7CG3S7BU{1{1pY`(+qjwu35mKRPVxI;RMnDBxI=;^%<@8D<SPq3FPH7$~Y2zo3|<*iUrv%YKyXQt`'
    '0BubUpIkU2!dmO*KW`z0mT`Z@yYRjMc%MHwdFkYno7YH}3#4FaQo!)f-'
    '~?Nj#`!EMfvl}eKKRi~M@vEZfDszFw7Uc3t(&x{VQyT9%+_m+;2yLYmHFFLF2gYoKkV9qR+1D{=qO3+_D_jn=)MG=1JU+fNvckvM'
    'P)aQ90d;Td2rpjQ$;PbrTK5@-6Iv-'
    ';+=p@gLV9fB`bZr_?UObG9W<oJ6;Ymgvp1qT2Hs1DNGW+%kbLjibPBggwG~#_!y>9xx7qOxtWw{viwu1o|(73k!(DF}b+ksYmNVz'
    '^!-3m#|?8g9-'
    't7o+L!HW5unypE2^#HEH?D(yUANV$0uy5fHUVR>2AJr)jv~h9;;jPXGpjG^G&>M}K20F$%&)LpD!Ls`If6?uIdKcoTOBy#fBCi%^'
    '7BV=u@U2tn()V8tBP<m~?jkIkpsO@_xGoR6HZN)F^v;aos@$nlbEwCPt{nKSLH$?oG!hTz*$iv29=r5l)&dnK2p8<&-'
    'zKPP1do1o@z=e99A99}`YEd2op}Jyw)_@hHp8UJGW0Jxk;X5evaG7tYto^^o>^Ji+uvMSgC_Ucz1=<L*8Sc6H8>DHzcOt(sWtq@)'
    'Z0C;My}n)xNz;9#y<Lx^B72!N#Y*k*`sr2z;SJeApPM-R5(d8VlCi2Zn#(!JNdxM(wQt}F`UyX1gZ|qkq@?WIEMyt(z+TAqHn-'
    '2n}Po{BEv6R;R;&(s!K_O9Iw6>_{~X+H+^j+ZgA5;lvOjRF^9ye4!Ssc{bPvoEJecxwVCU#H`G~=h74{k(yc}6wO`cH_zo-'
    ')?}5nvpUmpoS~>_veI%~gR^n@eV&K-C*asK3e3B7l-'
    'FM5tBK5p)5t~jhKOPQy$80tI_yTS#SstKoLZ{;KnqrqVT`0(wY3eE`tBNiOg+=2Uqp)zWSaD(a6y4y%VNzHK<1nc(4}=6{T3}v*e'
    '(-SXaDQpW@=veLf{l0Ma|MCxAWU4>w8II;fNJnROvKrcWp@2eRw{v+7z{hfeJP8B?#t1;EIR=ynIYK6FpMiC@p^+c9MY-'
    'Q68KU)Mk*$ZsWz+XLRsP9iNb~-&qhCi9erO~-`u`igbS+z+(c1SRY8H#FLEc1${o{f-'
    'li(k%W)QqC>PXn!8BM>&<d<Vbe%PcZLor+%d$m?T{7jDvZ7bgljZmD2fYwqGKS6>V{oRR*~Di=6gsMiIF*J_J>!G2X#>V371L^`@'
    'F~gPqNpzjNuj3G>OFL;gYkq;jEUw`y!3#mMCm+iMP0j#9d5i5kPt&u%!VI@WP&<o2$INWcDb0$o*VV%E%mCH4cIbHM^;k%Wl1P!)'
    'lFi<0+-t$sxvQx5DCMH*2nn#E^V>wuFbP;M-jIVl(QYo$~t@^T`I$C{m8MQjeQta4)3~={kT#gs}<?-'
    '`4eHcz1+4>d}Vh<IlX_dym9<!Cn$-ht?iSgv+Y&<S*z^V-'
    'S+XL;}%&zZSAgBqHUVdb<{XsH%`pE>rttG6yo)FoJ(eU9X=FxPM*LsRSj;R9Mw;ZhkJTWJke!;Z}%}dy}xS7g>7Q&H}>VzCE2U1r'
    'R_)cwHqDot5GS@w3xq=el$fjw4+ip*2uCeq*WixOR)C(j#bz&s)-'
    'ANDDat8rk*VQ4XADJ!S8oFZzB}upE2cus#DL<NCoTv8HT@msPU9~5`!gUGzqm&FNdle@7}0K)DW<VW!eN21<;}6d*z89_XQFZ;!A'
    '+|O|CHnk?GnvWA0=)U^e;;plT+O7{BE3p%oC~@uDURil_)mp%{ZFonqkEigiD%wM_U3a<y&Z()v<9`F)E5IrAD*{|3Y7Yl^XY*7?'
    'uwaITV|?le&^8NQF+o_TP1ZlG{(NcG|FvJ9Kpu5}Dc^V!17^A-XSPt2~5MEPF-'
    'n)QarxykOXjer4OVU|(`1A^^6X_D?vm8@irz|GPG>I`xVbEY4bO$3jssdNfM;#7eXQQwu7L|m2Y#i(rFsB9g;(U0?+#|k>N_MKGQ'
    '7eaTlPo}!Ov-`Ub{FXzSX&h)6hx|C)79W5fx{$WZGa2>w7}P`OB-?o(kx!kkQrNq?#nvs1{*FxEcyk^CWFP}?Bsbv_iLiI-wt9O%'
    'T(;W}>U*ch%g6Td{{17*YTP@0ncNoDf~*x3L&y!||30P%cE0X)7R+X`*|GwsPE5LF8+|>I-'
    'k&DurBX@Ob44Jay7~j}2UKAl)>_g&G>`(&6f=Ep*5+MyO|a3Yh3keAtH#7{BF|u@0*AmZFmn?KZKKRvx+2Pw#JA$Vs;Kd58Ab<xv'
    '}RP<_VLrB`WiK5L+6~_Rtox=QYgIqG%{VM*}iRPFQe1vc7YhOp-JVkVW@^#vP8{N^#T#aa#>bPS$VnHZjjriTZ-'
    '!0LPj5SagbEy`cEY77*@D?c(}qOJlvTq%d;~vlBh?`2{EP8CTO?Vk%bbb>k<?-'
    'LzWC((=?bVeC$J_qEl1264Bd|grjIdDGCO=&fJHqV{E4jR9+@#GaQPg_wO+N#3o3T61L@Yph#Jz*zXa~OP6XSNmd>fck$-'
    'Acy6x39is@Eq!vY07KMT!D`VX;B}G$3LnW+X7$tPa*lej_!PipRv{b<q^n#rs-'
    '=Ffyh=MktYs45ER^lqPR?stz+c6h_C>C3;jl(BvLen6t%_Z_^b7GHJLN5ce>k;M_Jj$z#s4=xtD%(BeVn0Q>J1_BDQPgI87%@XCc'
    '8<fULHC7RGxCVz#cpy<E{MX@ERuKK1T6}Bqh@yRwoJFg(j<sD&u5(mS8~o1jK)k`=ZeG8Z-Ykg-hiC^_~KVE2+=_O>v;mv!=C5`T'
    '|r%vA4V0}f^a#iAEl5FO#dK-'
    '`|3l`r6CduU6L|A@K_AM`=AIuOH#(aOdFUpdf$qJdRbM}W0>+kg=H{JG$IysP!yCnRa~U57@a>RAaE~}#gYwQ`)`Pd=u04x8#s9y'
    'm@otT152G>uah8z*_e1c5TRa%C4DFfIF!)d9G4`y;2euF!e3*$6TDsu_`CRD6x=LxTJPEVw+D*ZsQRs|sTP;Zq=VCxB|fkgk2;R{'
    'smB1oQ}$$o?#`@rZ<}XM9n@_$R$pDmGW(WNcgv`y)ZH_e_E2x5_z$>>>z7QI3qzMHgZOsaG)*JUv1+#bFb>>?d`W+LVw;sy%dqu)'
    '`f|ez>;ZnL;r<l(Dm0<2QL{6E(V3Z3=Ij82Qq0%$6>j?8z{TeBoL;}#1HD@JJs1UG07WF66z$W+e4&cI-wc_3QmL4eLpMqx(>1N+'
    'YK~{4QeXDn+GHF@+=#Zh=~(ef72Zb0XG+8GW6)~0;%0HHEOrM%mv>XiKZ(JEaXyg}8RCc8sUm)p#4dL<+hR^Bsy2fC#y1vqC=RB^'
    '-rB=l)`8UROJ=^l2uwAj)FGF4%C)^_H5f=s#w~rnZrE!8M#gMmh^!j;mIn}CiwVQ!wS&VLZZj1PpPysy!_HS1zq<Izpbs=&gJLHf'
    'HGp~n?Chzcnfa5lzyD#0v1IvCh-&%W$Z49v#Q31Zn@P(`-'
    '0;OuQcn4uUSYs~Vqkgw1Z4uByz{woldH~6GWAS=Ic|{(@$9*9j_y3HJ=dTt&}UeW!c@x7$f_+EvqDgG5d|&nN;<oDVx~&WR(l>&B'
    '&rC{PKNY+CnWJbH>**-<e84USderF&lGb#tgUVj;&d@Zm<!F2jX~hJjKP-TED+mu0&a$N@bv2!rF<2|ZN~$n)1~N#80j-'
    'Eme2=Z3w+)25CT!9sGys&`^Me2Jmt2PiMM@u+$$w8`0+4Ejb(OSdvK_UhRPu<TrO~`&`;LO=*J!l6JB$Pg{(U~vs8f-'
    ';*(BUrEEBa#7Eq?Hoi?<--'
    'e}iRz@wo@p|0Y#<p`%FZk`~oX+s5<WlT&>|F_bui1mw)91;a1=OQv1qB9{)2}YxNb%^$si@uC0mD?8&BD@s2FGoYAiE9y5#_k~yz'
    '|M$k1yUreli4)d`4;WKkIu}B~j*7gHt%Eka#%h<>$&}r&n$GO}`dnVRC{Y?=Ni~>^|ICW%@w#jopU_eV%xg1GyP5-'
    '@Zq9Q8uJO3hl)rHIe6lp%t(NqAB)Jlm?#<o((p#F~Z~f(mJdn7O7&sbbw#+f<@{o85goqq_R{l%Nnbe)Do+dHH|H4C5bIr1yeP(G'
    'HCFH1^Oz!<%DS*(|1uyeaUvdVd<x@I$sSNp~+JsIY9D}-gFU#W#F0az}EaoK@v~<CQNoe<{3`A*`?Wx`kHv-f@?E&dmJ>Jz-dOq*'
    'cO~gq5^A>3_n7$1er)oHX{rlb~(KgX@z{W8PYVC*SFzhS54(LCXld5z-'
    'C;Eh6$rD<mz_FwN1|^XVe|)+;QyNf+Ursk{}Qw76iqT3btIfWyz2X)3Awb7hP6WMO`UqY}}VDRV%}n5y8HY2>q6_o4%gp^}WSh{0'
    '&;Fi4yRP>Gd*cQ8z^lkZf=ydQHMUo|m~wjE%y?`op<70&B{~l-M=@cF1Yi%?#|(cu-ZmeA=~1%WjJ|BRqu}HqP#BuHM#kU6TY+eA'
    '%owen=q^`9QGKwkXs27<&6VM!jVGO<u6lhIPJmvUa|`qMYxv6?yl7VxiBEAK$AUOGlB7ZM<dGzFTdT9I<`;cwIbxydzkMsdkk1&V'
    'h19vD=T_+GDAYi{5oM&o5mm<M4^FeQvcWetK*Fh?Gxvx18|4aCA46pSD(8(UW6YtSR+Jg`<1xwo)%Wdhozq)u)G?uLDDkdgxx*Zj'
    'NNN44AKKAx~BwUFdv1K+B^~qvg@(pyj!So?0`*HnT+|x^SP9edYw(xxHqyq117dimn}rqIgFWN+sPW>!vN(f+;93WsZRDoAo-'
    '}lG7I!$#vPFyJr-5+})Ei?)d$SHxNMu!vU!qpY<sA?niDj3e4GV<67J>Kfp-B0q|(!e{?Sn15%PfY-'
    '#YLBzeK;GBq@~<ZRb5@vNZTXcC)kmOO#0#F(uF`G$+you{{9&udFNwsF@w^zQGq_aC+n51LCyTa{Yy=xOb7as6m#jckX~?t`s^)&'
    'nZGqws0t_R7-3jDwlI8<2{RZb4?H3fj$N?MI@R&1SA{*|g7Os^KW$5>cUUsOv8%lp8-'
    '`YT*Anl1ozE<FAJ)N=NS_@?bjVR!`@r^d7#s_&X*cxO|S5FC!@k@!Vfqy1%(|7fE6^kNPHBf)+!<%Q$p^h6Gr(k;&6bp&pXwz=+-'
    'SBdj!ozJ%CCpOutmWp{rq-v1W^Wes%Bz)K}&wB-jRb7Z7Pk+EZf&>{m#YN!>(n$aY74Ee=o>|OxhH>*Uzbp-'
    'd(1wJZ!1_Q~|PoDU|v++}nK&t&Pq+~PZ6aoco<6)Cr!RIi<rsgllenxDT=!042m>+@R+~yHI5J&BM)w7aYnl#H5n0fTr%u)Q#yBB'
    'YDK10Lg9U2{d3&r2FZjpn}nOma%KVD%{BRC=XM_@U;c=SxsYMty&E1!Fj2WmR32rS}#P%trTb)P@LN?dh+n&Ur=n~?epT7{BRK`2'
    'w$qeSCR8*G>Qwp%okLfb@;jDg>1fOhl!RpI-Fh`*Or`ny0kE$j66N@~Yyygggy*RoSN#Cz;E>E}3)eFE$NnWwP>n$RH@L`jl0Nm6'
    'BbhOaSE*qV-O(_~4?lm%ZjS=Lxt*ECkqWP>efn!?Jetjn@okPS`b?{2Ph6{ox)v(t~`Iut|o2GW2^T?eJKz-'
    'c&Fb%9@9+FB~!blN#60?bl{OkT7>g#e{DKl}0j{P^8?75WABk3XmESAE*#svEL`$Wr5xZ4s+V0>`VF99C!m!GZ-mU?k_~7oCyhBm'
    'QWzoS!erXP)fDgxY#xNYO+d?KljAK5{S)spnCV<?iK*2|?41QC?_*pb9c9U*jD1f>nZfS+H5KrVUon;geaCEY?Enx@1{}f>>Ilb}'
    '@9*FDZZAH&aM2L_y^W%*+yIb`(}g%kxQIR>r$=0UxGs)xkuB<sAl|q@vi6q*#An&054~c-'
    '$W};JHSVMMqX7Y)138UoalM|F`pY=Oc!eb@@Z*-'
    '{*0K$Mv8yI#S~lr+!R)Fu|!C{T|J6>h75dRKBLrO4_iWPLd<38NG=UqxqfRU%b)z;^NKTde9BXg3;*r>ypsXN1ck(JUIhPXV`4J1'
    'R)VTNWu`h-'
    'f2|*#$rg9;hsYb!hu!weV5sA8tjJOpiZ&IG{;PQ7jQ^?BN+;r=zIZH7_PN&G50>Z!LwM`#;D~t=|TpPG*Ghmk=Y`OKDFl^&MB4P0'
    '{s2(;OW+$Jb>(#^6B^M#uURux4UdYsbcAr?`=$>bljeU?={X(8cN)>O{`$Ri>M1Lc`ZF3!TbMNGBH0Lp|%C9B_LMQY0+R{h^tSKt'
    '!&}`$~MIo^v4<U*NxKG1s3hgT-Q4DY>-'
    '=h)O#6ro7~BA;cee0fyW%0@HG9f!_Zq44MP!cHe+I3sq&#rammQ3q(G1TX&HLA&1`d*3pa|Qa<hF!EBG+G{SrQd43UCX;PW$<rq|'
    '871*;%~9=TT;P-A8lvr9_AjW1`H3#|pyr?r5i9{C=O{&M7|(r^-@3o4CAZjf%xL1rc+Y-xFUDLuCO4%>-'
    'iOHl4yNoqw8Qa@Kl#dt*h%@Cqeh~TR4*T;r?`UQFmH(Q@(j)W*-u7s#@c%X*gh#GtbKoBUb9-'
    '({;SB(l9?3Yas4Af@em@bb{0e(M5O)b?+4)L0k-'
    'ld`PH(k`6S$CS)V^fQpmy<Tr>3DNU07BIdY@!j>uL;}6seZUU2QfxLdSED;j4sSW&Yl)zcQQiD{tz<_r%H*9R*UQ#WVC7kM~kJ-w'
    'q~!~lEnn%IIV+c4q)`#gc@WOq<xr1aZWRrvj!(ucb3!B90`(bFA*oP{=~<TSo-'
    'G%lS=k?SMI}|zRDDYdGdAeJ_^E(<9NEz^(j%nfy9ZpISmKS27X-'
    'qV%q4sSSBzt4Zya<nQX*YeZyNmyY5V0PhFoaJ9*k=^YhjTbMn?*aZb#7gs=eSu8E#;kTTRZfJu%nAew~C)3_g!o#NIhaoaLIQ-'
    'z)=A3l>!N*Iw!Ya3f?R2h>$I+r6YY}e5~b}SlZXRUmkItOr8Jn3|Bk&;|JGrVY$9lSoIN2WQ=3)5!hb*yhQYB0s%D{M3t0CAH*Mi'
    '77)(4%gVzA_bWti!fZWvah#9!L4r$4Y&+F<;hT5<2y1b8I%>eP_~Br;1bbO{1%ME`d7gmcBg8!4EFpx_BLdY8O98zw-Mu7b>Qf`o'
    '+Z?eS)JdmoKdjg!r^|P}v4mqpY=}zKlyjpgu^frXMf|drK>8J-'
    '8@{VM*o`l~YqOE>_fp7l_M#AS5%&idv3bx9%f2Y;HI~4nxgKImP?{tjw6|Z%U=M#3k<!71th93(|QSIX0-'
    'yU2fLM^3SR7In#Y_(bF=k-tqw77gG7EoKoN<Md8Fka-Ugiw+<#N#y&EHJ5c)Xn2B=GsuB_e6Fy$oOGPV`WCXFzZ<IWpZk1dIQa=i'
    'OB%tIs9Cl~_?xcc$YF_T>5e=m2doyYr>PBvLX5WT^@HO=m{*-!lpY_X*s+@+ZHrGY4UoPUA>q4>%d(9~m+Nb+-'
    '<ot@wJ6#BeGag2BO>mDc%%vSfTu^qna=@FO9r%vTT2&CC1ZCzKlFBTKz4@GG^u9rf{0Bf_|475z-'
    '@pQhaqVuImDKy+U*GIg&$fslb?*@VV1gK74Xu{dRlgK9{ce_qd2ZIKAX2?4u(YM4!(CcfYC1NJE`es)^!!t96n|)16b9O@@svpMk'
    'S_>|s0xZ<EXc+G5log}b-w7MoKSdTmN!T<G-'
    'yN^j@=C`txrp_gMuV#MnTavdAk3i;dDK}6;y<IL;L=!_<dc4@wG77Qz~<Tstm~`axU<;w7U=bP0v3vj#zFGy=MAB_8`k^2pD+YQ?'
    'NS!Op~AyT>d8nq;<Z-'
    '^61Qe{VS}0zeTs=e|>eyXrCZ2m|duBovfW=rr`GZ8diG214K(YYCm~oyCv@d9=KDI8;#Q4v+Cm&UEDfZs@z|<8>RYw%a*q*hwg*Q'
    'j-#CKwwE89j}&QVHLQ@;UZocmE5poH>E-'
    'a@#7ZyQhfC))i*ds}Jw6)Tm&#lWH|s|VJ{QeYTz#VK99pM48v^Hg{;GR;*J|3^Pc|h<47ZfCZE0B(ns>LXttYDY#A)fJNNnwd*}~'
    'XflfYODT%Wn?yEe1pyU1mcrc1438w;CU9e@4En0K39r20himZ=QqNWE#gj%Q*#VUP)QVZKk$>!_CZEVg-'
    '`f!wDRUWT)V!X~EpO5#8W@V@D`J@bB1H0Q9{ePr+MLV+fwi!2z7p><Q{%DIZY|K&R9CwE%6X&E!oP&Lg^g<K0*wo4?yy0=4mhzKG'
    '?PO|;2UYoqhUdH4#^;A*0z`y7`qnBWO5e67v@=l-'
    'G4JxKLt0ak!jdIoL!8C^Fp8OK&WkcF3a{y?4n?lDo%qZ*yRxn_QNb&Jt(B7Ua5Ruz3x=3p_Rfa&vA-23ShyECFQM&un{-'
    '<G&S!SPU*tV*~CN9i@X;fc=RG45^-'
    'dLoIPFBnrnykqs6Sm%K`GQNMgKp?xoG*La(2TwP)TccM4e|_{e^C=vNqm~eqr}qeR#IE}l}Ql;k)OSo$5|DrBy+wLfSC$nf{%CMA'
    '-r^!`c|Z+(u-0-'
    'Ix{4@vDgDqY{SMHv$wyyx_S4>0K@_7mN=F6h`dU+&&9DFC!i$o<>3sNgmW`#)M|$?HJy`16I(CdL;}@|pT~9D(goUjXC8i%?vBd^'
    '7m_$4{l0iCF~!7$>P<4F2H5Pzg|r<!%%=QJIr*SI>wJX{`p-'
    'I_g7Nk|#i7>YAjRX$e$YJi2k~nC?KfC8S5aU_%VSfBBt;;4S<%>%EZfNWC9owzWL8jQK_;dyTjnCke!uH{-uV-HaXX(~ycrj3N!Q'
    'C&I5DL-Q~#|?c~RT6RxWkw#^1AHz2;-No}Z&8SC`>ZV3w$WZ%pwUnzT{FZ(K1F6_uc&>K<5at+#bd9f9tyJXEp-'
    'X|u7mbo68nsLfdJ)&+Vc0d8SeybXi&y?zGw(t0oW1v7x8vO8AbYj(wJ2cFAxD-L09^*xTS3{_Scs<PE9u$6-'
    '!IpwYx$=L6e+M`+eV|*2Kd-B@v^tgc7a^TlvNyt{rz{Z-~nxYz-A&Y93Tc*6p+e<sU4_9Cr=9#-'
    's_70xJTf1Kl9>oM7bLQXIO%HWZa>HP!!1u^FsOf-rM$VW_wq{lRq)-'
    'fqLR2y`){D8G1Ol44v^*_wNy;s838cV#osT;offyJ>bTWUnx^{SQe|L?c-'
    'hO6zY57TN;WE`Y7+ED|&`c_UOT6cUndZOng;nOIj~9mM<MZ}+^vv%xqG&8pWzukFxsGvItdbe{Pa~33V%>6lw#m4^<Z{`Fb?VMpd'
    'ayYGD17z49HtFme{Sz0p|5tr`cx-KztxQz|6{ne#UD+B8s){cJtC|yuXT#|6KhlDNG@0q$N;xsVH&q!VGeG=nF+K8uNx}#WJ}50x'
    'pCKTR)>*{<C1}6??%O+#;<(^V=fqg@E|`q9d4e_Y&@7!*cRF~X|qf({qJBA`k?c68kIr~rSq!kAq__DJYKGo??vA;XH}m2@5q5OR'
    '1|dr2~JWcHN}FXN<zU<bDDObJUzd7J(Y$FQ!AbDO{Q|zUtgkvK6j#mF65cs_)+J(i#K8@V}e?ot3b;Pe48J66~ejESroLXD9Wd|w'
    '&)3&EqeNHwkp;&XI^ILn@ra|7j>Oe1Q0|h)1`j71nI^A^{Y{-'
    'D}{y@ykVZRsFYm{;jSp0P4g1acF2KeI^GP`*YUy{WnF~h#tR^c7sZ|c!lQdK<&=~fm+!;z3^s<uDT6dXT)jpeP$*aF270eo?0Q-'
    '8TO=6B{k7<pF@|@%<0f3Oz4UhzGd4Dy27@dfQ=GDc0n-'
    '4QWwIK;K>L&;#}F(tT>gs^Vo5BCV8q0wkJD6GFqE!{3M<Z|qed!p%ChfQ9Kt@Le<mBPG>0y;$*R~<4f$aHH<+m(c7E6S|G;4VhtB'
    '(h@Mmm<J%E36PH2xA2A>U9g$K>86=#!nHK8E}rfaqm7D?{ym7+0|RyR;xy&$OYK@~++hq*q^ZLb&1k}4}AD;Y#&m9i?ZM!8_K1?W'
    'z_AlsTjv<2Mue+w`73xr=^{3LPOPbF6ng#xFfOw>}j9+1k2+(M>>5=FnvS+6A^mLJf$>mpj7Z<0F9;3fvc=$>wbtQ0w}-77u-'
    'n{pjR`}A5}Rlkc0k36uti5;^=U;|ltfs!DGvgk&$Androa1umjhe!}1eqjQ5W;j4sqOB=<CKm?Uv?u=`;mdoSf9d&x*Z0>BHhQ(@'
    '0}@tKiu*c#&vIqV*hy@Ji=TGBW?;H1X=N$4sU@ybYXyl|6l3$DXjMs3Q-'
    '%v9<Wc{Hj3nocR=p)Ny=Xmxst4<PvT$_5!whsh#Qx;uMBBpiVQsK-'
    ';Ik`H3ABr0FUqhBr*{i4jOz)taOp==oTrJ`$@4QfU=&_c3h)A3Qck|#bprQKm=?`Nf|o#NAyXg6Y}of}l<7gV=^a{Nh07VAy$ps$'
    '4HH|wm$sVYqE94=vBv-vI1A{(JaS-#J>{-Ku=8Lc=I=zeC%EENF$G?Fxp_NlYRpm-'
    'A*OIy2J7cdOH9e|`c+;7Z9wH(qL$C=ALn)(Lq$(pjU*6{DFR)K6YMe(h!A)$)i_`uHyb29Q$|_OY<dVr@T+#F)#IOF_4xbFhjD4n'
    'jVF6+DV3%Q>TG|#*nnX_=yAXP<gcWr;;0K?oZ~d9r<hp+sk~~)bO<W><*?Z^h}uc7&2;`65|52~Yl=%#<}sgRY*G^|W_YA+dQs+o'
    '_6+2eY5)QzHkH#=Hx-Ff6i!lPoL>^$(M{*bhwZU(=Y*mSI_!rxPOY_rBcMD4Xdf=2>h&6BivT}Q2tI$o7(y85to@1dJwCs99ru6G'
    '`Qs45k84Iv%!;7rgM;!7D%Beimc8ehBXpZGcg=djJ<QzN4V###O=<GsFFHB`)2h8P5q@vvTAi2j^zV)48T3}!!YnxFgb1xI=A&7H'
    'Jb$P2apw<U3VcMNJ^umS1jg;#u;E=w+|=C+M(um><%7<DOyu&-'
    'R@u1ozrm#b4)d64{^OTd>Y$mh&QD;{8B$bnxi4W$Sn)3%UN=j1C7*XkHL3<u+FN|$sF~{lK)S<C*x?*u7_3;s#(@}{U@43))E3sd'
    'V%ZOh-'
    'K{i4lPW9YG)#Lz$=0osV+gP6m^x(nr*owF4VTNw#AMrBqG+*=U=ojMOpXFgf+$~{*<If)Gb?UX>RxtAK3oObT2bS_8KVg$2K-'
    '_2?ykQU?22m!4#I~pxyJWBez)Y4NuaoK2pcOo!AwQ5J6I9te%9t&AiB+_2`|)+T$o2#RLvtUZ?`?O?pR==fwksi;a;(z<BwX<b?V'
    'nVy)6sE%T@Zj;fJ^5fD#yHqNc;02~t74d_N$oX-fO*SECxw3D~_i9BDM6Hom_XBDG}#lhFhcw>i^4VyilAnlRtu?8vwrOiv72e!r'
    'q?ob=CYx@{OGQ!*?|&t8`ty~<zH5ZE&oD|2+dq%^Q!!wUIzk8?)lBw0hM5w06}O&AVt^v$dXgpBo5_5EvQXp%KYj#g>-'
    'BUNPH1D)k}o!`PIs<HeL6qt|T|8EnWg~ntXf!QLq>$LoFU?3^o;6<o4iZYa0HeDC2vnfGCXjO_E<qbNVyGWyyPm#vK>mLSAW5aLc'
    '>*h)sZ=yWi%XRJVn^KL=q5{JylXq4lI>M)@kNwPOiPmu&r~hV?bNK&{{n&mF&hG~m9@Mem`V&vKHXl6PTxHfD?%W5fXmjUqZEI`u'
    '?%K{Fy5bMFcMtY9*7i47nAQD<+duGru)K6|Fm36HS*V8X?`t1ngS?p2*Gpv}kv8+(9$;mrivCniW@>)?C0AE6(E%k1mGH1JD*KXZ'
    'UKqxQ-RL{p4VqQo_Rq$<phPKKm4IFmg~Vg(^<x`z6068kHhMph0myUlCtAYoYc3A2e}dckR2OmKS;uuMaedPyK<boS^5R65pZNa7'
    'h;n?xZGSec-j#4m?XPcAyOvBOi6UN16QwCL)gD^M)$_&y4?J>O?0y@fK`DxYa0Wk%J-'
    '`uOlh)65&Z}M<v#=_D;M<I$bK0dUI(y!=BEk-<ff-iQG}DvdVB@j~n)GPOI-TcwzhTzvzGug2=M&wN8OiBBKzvN+tBW@f0oD2Q#C'
    'n!ySTmu&S=7kEE=wkhHYUL;Cq#XFf-@f;_=kC3ZYP>mUD%7}WY(Qo`VsSwqUM5Q6fCAsW8STF{lM7M|1E-<(Bsb-'
    '0+UMV#>GLJSw5hkELLDu*0I2<2)~qqrn07_iL6|ZHCfRV4IT9?C<vi*PIy&N&iJAzX1BIKpcT<+>9StQmHrB3z>C9#Y*dGZq%ydq'
    'YBOG&*Q98H*b7XZ2Se))D@$kcf<pap<1h(z49F3<Xxw;=iCgIHeG%;2r8@erP0vJ~I{6ItkKYWZ1#8XjQ5hpyh)DWLO!1IpE<n@!'
    'jvX=^PA}ePlctl3Y_G!COqcz2Jja+ACYUOb)>nh^g|Q6;KeghwX2^U-_*3T}I$uwezfs-'
    '8Y8$DPxrg<kLZmkm)?9a^CYhl03Su@<-'
    'M0(OmgzO)MC?l&2lUvyjNm_j#`{?uM;+86eb+v7lDt`YCdvN1g@R$hH3Sx=_o9NcCn8~GU@yHg$nuNAC69HhlbFv4ODv1kX_9^8_'
    '+nGLUxXk`4_)C#C1#Zx+wlVNSMrZ0r}<mZI*4Y@_m*Gd0@C1W4P1NuD6ryKAgyOr3>MVuF~^DV%glWrMhJ5&d4gez2W5!jK@*0^6'
    '0W_gSN&5DEgc^Vbiii><W28pyL-gVVdWJ=Eg0hXD%s^ysbHvr$d=WD$wEt+H5I$e5>wNKf><WHq~)VpP6f+jB3a6wn^JBsAeCOs7'
    'd|^+Vw$a{Uldj4Mn}dWwn4@hSY1Y)Dx+}_)W=A_-'
    'HiruK}Btmo-Q^qep{GXPzddsewf;HT@tkU?e50n=IVlMqTMs}eTNb^aIJd$X*Qo&QqQdme#>0fjb-kdUIny#iq0IMKdZz$#uoTZ?'
    'YjgGT2SI_G6BOU@`BvU3hV_avm_fQi5?)DYt9L?Oaj;G*8(cBJ+`PM9u<^|iFJ`R9@TSBt_Q@ks?16i7TSKL1;^56IVTnErcn`AP'
    't}}W&4Lzr={3%$a+3^dPQ@emF)lXiM@{Ayn60$d>nlT9okInk1U24%=j^svkabbhWLQaL{RU_~LE_wKS<nqLsH1Q;N2zv(-'
    'eJ`Y8Y5YY6K3&wi=5l&`r?ZoIcs)31Tm}4@MExWr8D?p8<<Z8T0}@}j!3#-'
    '5_8dl?Z4@K+WEZm1!gHShT8X|rV@SeUeGbqCF$ein@;`|4K1Vj^KIu#me#I#hCZeV5kL%gnoYBoEfj<^%Wn|J>=tZcZgoEBJVUr)'
    '=h-X6!6>WOob48lL1qAiF6Hl-OtZ>P=l2o#2DZg0Y~I2CReY+U`amNv&-'
    '@COd`$VxpLM?LXMxp7ySFalmrR!$qj>gm+6SpZs!`n!KpW_$w4)X|VrA#RM=%LPZrp6e<D|S`yg(!rK~r<JXfDYxJ<zC(i&YZt)T'
    'udCjL@l!-x^fFA*>X%Bc2kcEaUH`wLXc;(&}P3*+gUL{O;mcU{d_e#A>$_)CE;vtVqQ4o=9cfX9X#&(Npc=xtK%0!6-'
    'tnR(qrAH&E}2AB$4tzUbs?Yi8JHwz|xSlj9@=+Vuz&FHyVbY9`D<gAltu3v3wnTV)Yr?|^mui@5Fsg9V<D4FlvEI^SOJSN*Cxq1p'
    '6DqG)pAMW899=%QJ;dR)=w2!>tR?e;6sHDFqmri1PztmNKpbCt9w)Iow}Kb|wNn+i41*`B9aP#Prk9N%q6rIs^Fu$|i3Wg<0HQ^+'
    'ZFGCrW-ScL&O+Y*(c_`;NcoR(&D1vErs7T4)?MB^6MOS?&yo-Ey;qu`3!Hfu;m)R2psf+pegjxt-Ig$E&5w?nRNdNw(uD}{5%v2P'
    'ouqLxid*GrOIkZnUNsfs9<HBA*uiXm&oFkltkkOfg?WA`N61jVZqzU<u=<%L+<e?rH=a~KP;c<ifsxC_N2!}H7|KXC0XoiJ&h`az'
    'BPKR^C;;wvAFz2WKtLOY4OBxJA168LC;huzQgM!0^?ZmM8y@~+R~`iU)ay<|nh(F5X{P8jyX2Gh)tpx^jXft(y5nyJu@6SOc8JQB'
    '5uw~vU!Wcyr>wyM*NJ%sTp(_LTgltf#$Ww9g@&C<*IBDC*uuz7u(>3oDH3bMlCk`4yTo1H&1sTg4IK3MoI3PK~YN1my-XMXn~92N'
    '$omaY*2<Ipm}+{F_&sx+j-N`h#xg0^6Nz4xh?A8b74rOqEO-'
    'k`z4Ua<YQosVDYyA|PH2A0Bp^8}570F<xdWQe|<POK;(@w^S;(IZfQeNcX1gV8D=qewf6%;ipE3Ni(*3!g!%&MF0D!2wy59PY&b;'
    '=jzT?h%icj@Ej)tU)BEnHHl*W{W79Ty=fw^^~N%9O?R);TMIyf!lRiTL!O|d8wopWKq*KO;SWdw1}<fl4zQOVJ=wVk@~BBG9+^o_'
    'fA-A$3`h3RPgfq`^BZDl{=o#TBcPcx5a`e$O>{~!lIRZ2<@9z`@~F<6mtRH(#M9v_Y-'
    'r7CF#<ujA<jCSMtV^2=L(ZkAHiHpwGiNg(LY&s5w)!pC&=j^3U^-be^=j;PDw)rm7#<#Pzw_IbU`#`%ckBjn`D8z-'
    'yYW@XMHs7Zm9|V#svC9P8AB94zfD%?M-'
    '1hV>AX>G~P=52BzvBku(4S!i^L`t$vy=LWnuJTRxsXPQ<YOesjJ^sbmQV^l(t*M(G!(r6EGM<uN@iC}WdELDbJ!e(KFO<zHJhf`R'
    '`<9JQ6V&0ZGNmXH7Ymx*vWf+A5NHb2<6!<I}T7eZMO%!!?U}LT;WgN+hbJ+NCv7MAPo%Lmb@%#=uWQa~CVXe1jV5qLc>FS(0#048'
    '_nkm?8^Ma%}9PaM1pleR1%|j2QAlw+|FI_s;VRri7tPHwx+$zgjyPFiZ9)fSy{UmzOHy}ZJR-'
    'H<fomD|8cP_cBW|5nR6JHP&gKI4aao&P%YYr<guqn|3=<*qNJ9_cw;_ttPsbZg?Z+?!Mk~hEP3UQm$phi}_e`+5!te%FR*oM85>z'
    'b@eh9b#=scLctv+%2nzrJ{@^9>q$f7AJnxwX2!{R%UHn88}grU$0zh`HO_GncuGB^<-1$b~Q~<IFKW`G}7<vD9%l*uH21L3G-'
    'JW&b=KQ18;bPs~iZStbSFCV|(-'
    'MNe6l>a^)tq{{WA<}R&luA)zM>)|q1w%Xs_JzAr6t|kYNOv|xni!yrUmg%+4obLDt&ox}GJ9U+j8i;iBjGH938PwZ()fw-S_}a`8'
    'oRzsXSZbW<ybWK`$@<nS%wZdmI*ceN11Wb&4t;PQ#`6<2Pi=ZCeUBc+b!ucB!%+N<9pW1btH`@j$)4%+JDQL7Wv}4kx7644Y3CWE'
    '7hW|chcTq0cqfavK4?Tu&#5IP4d*NXVFsm4RpI<L=CkyX?I(V_3g448yZ04j>CDL6Rb+jLMnU*N7?Y|pmhU1EHl@Ff%e^QFsdm#b'
    'p6CE!hu1UABa;gYR=MqFu#e=3^{sq)$jZ0t(}X)kz66abNx8;ycdB&$aPi}dpLRa){26)QhWxA4w;DeSP4t8LOJhO3sT%VXg<RS9'
    'd_*btrUc?Kiv_ueGd^chwmrW=$+tklhkm)){Y<%gFhn~wG@E<X?}H~R8@tP!TU$@2Y0MOw<(C}S%>-'
    'TA^WAm@dYOWXxBSTN<#pUbd<M#jK3t7N8rR*bM0C8xY*TJfzf*7A&H=5K9!I}Th7Bf#ewE-'
    '4s0<5hW|O#Mat=kcyOYg<yRS>$^(q6F26>e!#T;JK@&(7yb>)?4gQGMSUAn*;Ajl>UOI-+}d6ZR!3z`8-'
    'bwauZRQZNuH8Iq|J53(O8?P1weo^)Noz8DNZ;vvr45nF(OV`qJEoL}G4L&s@K9(9h2RI;>Whl&Kq3?kKi}iDR3={qT9p%HAUDpml'
    'cKPnC5@LS0VY-T#qKJiplB*?KHR~mi^dknzxLC9mH@<<qDp3-'
    'Zq9jYAs1&sErNcGB&=k>7Sj#LGSVc7@wqy$>Rxo6xAm~K5%3`*){lm_4HdbXnzIX%Ia>fw*BO5v53Y?@UoKoP7q{sH08|LSpoT(`'
    'NXfoB=9GQxFgCyv^RZSPezWZjSV%DQ_+3}{;bQ-R6n4I87`+LI-Y-V{-'
    'Z5s3qfpKM*Ui^BzM@|j&i&?}PE!rxVswrJW@w@Q<<4aN_iPB<l;)=3$vf18lE7I<YqU@|}hMV5e`SIg>)nn-'
    '>vawA~Y>~PfmhP@wTjvj>?Ug0}NOGg&yM}DFmv@g=md>_Ul+)ez@?-'
    'OnBJHe(6|(w7fbVVl#8<Zul+*hM%Nxg!c7l?4+S)#W_N(}_R@tw+?c+zsEwX;v+C5x@b1y%B@_661>iumyD@uFQId$wuZtbzO<3D'
    '+%M#qm%;ej^KwhuS)0pWp{-NAkLPRzUOQK^0u;<3k%tEZbM{@KpS1NgDdb`L9Z`2kleJ_?^~JlbH}{@I#esfR5ms1-'
    'M@`>XcG{l?+e>WLbx`0K*5w3bb)O<O^r7$LOwn-st#h|2W=S_Is1t+Ho@Mg8*DN)^<Skf5>|fi4>h%2%c?h>gLCoS7lpb(&Tcoo)'
    '03i$(3G#y=~x-'
    'ObiCbI6qR+qBt63;nzx8Mu?zMe#?IZHrm!A}v2s2i1pgB%+}iB+bMEoxGu?lC3g4!qT}}PnDz@k9W{TP0Cn<1U2|?FMbK;=jSQFX'
    'CEyW3{2S#Kk&mUAsK_qf1phG@AS(IPlwe~-f~*WE&Iar8rp2nF<TxVo$35D$f-'
    'XwhzI}E#g9SV`;L}+{I7q7`}=L@gU%oR>#IwyQ9`b6n=V-'
    ')bI@>txQ^iVw0cPr?|119b6BGjvzCzsRuwMS4@$O7#@}GQ&2K4fA<bk&pLwsSiJ@}3&S_ZFM2W9|Zu%wHteJHusS!2PUmoXu!#oP'
    '29_dC5(^N!tL1(~6l<}$y=BK{E_XmA}{lzd~L%&6XKBI*TlN~Pt1Il{j)!JR4z5JtTZe%25ZRcO+ergC-NJ6k#mC|kJY$bA=Lun7'
    'rnFSkB6_2l#v?_KTy4Mh?TiM@1Dd5`70re7K4O~<g_<gf6O=Ib~6{=37>R;~|y2nzG(ye=D!=#E9{W_>+jYGtpWOXy&H|ti_Y}QO'
    '>3u!lKl87HQhjOrM-BvVN6(yL61P|TDH%-%ZKQN<aFs<5yo-JwkVPLwnN^xrO)j*tUSaDoZlK~WUTb1ki0={F;p1=&+<D=ul+9Z1'
    'Vs5s2WUD+4S-^Hn57jNN8Ho<c{X?2s;7b*ZXw8}6vF#!4Lu(ZJ!7jNSCdBaae5m|9_jy{0^b4WOu%gK-TPwi8O6FCcBMAM1toZ}<'
    'N-'
    'LQDc;uRulqNZw6L6QritXm~ZmI`vYpcQn<R<*JLDuZ?gKiNY2u)cqX1PiD!ChUJ>H0Gox^)SJfq)FG!pEFw65}`n)?$!~#qqk>_;'
    '<4BrP(EBRwy6Fva2I~OhpG!BH<I2t7c2=AzZ@@Ym=+533Go5Y%_XYgse-VWg15T1w#RJlFb8`}D{I3U5Oxp^P=j{G#?&I5R|V;Tm'
    'mj$mGe}};ET#<eYt5?XH$ZoQc@8^gL;$eGYz?~MH~m_U5)Ko%o`Gn?#4Vg{@bPsj=hDGZw}x~gP0v3~mT#)>lmds8Ss4UN&cf@VX'
    'OjR=;$hxnW3nz9^&2A8E_-?D`K0~D-_YcBDvB=NoEv5^PR?J4SlaYLzwV_Hpimw-$;J^`(A|-'
    'POd5eVlT$4IN)=Q7zDv&QB$yI6ttBn8NJVr&m0jNthO&q-fvFVuC<^G~(-U)`Z}g8SX41o!x?xwa?Nv@i#LWQ-'
    '8d0t4w|dW9;0iKl2%Mt52CdZb#4V!&%&%d}%?Lp%;(ozWI-'
    '~HlMLAJvi6)x(IFOE<8s_8ITdAOlS2FoNO!7;=x_GOXD4iMcBjthknMr=YVv;va^v8Sttn;7H{);q8l*QI9M0Jibv(n91Fa-'
    'z9fmr~0E7f>5_!MomVN)-UB{pSbZXT^MR@%s1z{XsFErPmi;q48pptG1j3v}N1_-'
    '*QynB{W}#t1B&uu<Y{KkzF^W<7J2xcN9{QWs)sRjqFQhg{;Ab4<5oKMYMQtziz%u@Y_{Gs)=oxfEUsXHule%C3lor*kE(q@K+fg%'
    '8s3Yl>_J<FfNfEcsrUzhVeH-WYm}#rvQ7hvU?ET0c2v^hwnk=qch{T(Qsuod(BuR|qFtGsYK2WLp5Q({GW0mVKL&MAB`CCEw<#BT'
    'KV_i0g*^8j6@qLJK^V>**R(+$kwFGE|LCvq=uokxzlPN&20<=G8m+VsWvWD%e0{8B?-'
    'mLS8_U9NsFz0Lbe$d(dT=8@HC0R_2%sL2&MSW;_>UX*N|%7<mQ@+9+7WU|KlwtLIxH?^GoI{^OJTkM;vqf4Z{gADd=X*<CAp`ok@'
    '`zQx)*`?g}%o9C*|t~S<Nx_``y&2Xdk`0lCvkSsrJ-'
    '#tCichoJtvUX%ts&cgFmV~F)&H)XB+`+0Kx06~!FF%c7MQgTi8|up_Ty6`m3a_dX{dw7JnYS|{uYOG-1b;njTE{Rl-'
    'w#Re1!7skxk{m&I%mlz?6P<zvUFRqNU<!JZK*^|QBk0W6wwq*Wkb=*reTU!foR_^ka|lh+C^AIg!orjq?v=*@nu-c`BQj#-'
    '<Pav{Ku^nMfeki^&$*OttfJEh`<SA_A4&XuYXHdqR+<V@g^xIpfXo+FfN;c&F;^xgK!h8&hIIj<jaZ6jU-'
    'B3L8Y~1j3gL%pVYUJiD?j$cWH~sa_p%USLe-w%G-io3P8v+AlR7YC<=&|wxdUs3bR#;0%$Zpna#CvQY7C0IY=p-'
    'lX*xf`jF#Z;%uG7GoBXcpaI`=v*a{kaIiIMrkV>bk!hjz8~FIi#hcV|^;WC^{v;;MO4(Lcd^y&3LW@3`CKbBOx0DcC6m`QWNU|=A'
    'H%ZJ)%c_;ekTS<gw1If}OtT7s>daEz51bG=TocH8-'
    'w{IhaAD1B(loZHlpU)+s+dJ#la`~OK+7viGC!kYUtq)3qsGl(5o?#2Wkj_vSd@>Rw#%oSX17UQ@ikr7#TSN$a(@bQNL<}^I>`yXb'
    'kBFfByW*&*m<VoF1G0H;F%ceW?Wm{9)uF3%D{zY$i_rP$mR%JibF-mven)Fyaz1enFC@q{UBZQxrZNzaVE)}qH=1Y&Gg%_q9$CoM'
    '|RH)n(YC1Yy-'
    'E9EGDpr?#RIrG(mlyUvWl`MbVf;bDpbslW%)%hp=Ack`{jG@oFtfT7(wpHy3ZBN8kgRMDRIfqx*a?U2qKFX95lqgpuA40ztR}7u*'
    '3x&1SO|VXN6QnJ#br?xuLEkf@@Rnf+-DxGEj@NG-LbMTbsIwcp@K^qM3T)SD2PtF$*JCpHZFrfA<?L3vKcVpfUS9P*8gi~5E102>'
    '?U=^gvH^A7&{6sGxGOdlA|j3jI~TYlS&S@+UYzQ6g!0bSgRkJybb*-'
    'sz!gEDE4>fy*8t#o%@0ls3x45q@tu#85wz*SJ|qQ9px*+a7g_?_iyM~?5(l%ToG2e#-'
    'DdG_cQEig~<k5fr~E?bAb&*K(=AyO}~)`B!{ORFnOd#^E@JF5>54)-'
    '^gwy<#8(*AwStJ*w#2;Y~smp9jT4rjbCxCe)L%@@fsJgEDAvpR=i7)~$@FO9OKbkak-oHSY!bDrWe$6xa;WASM7aAkwp*nN1gHaQ'
    'vL6jMLus1I>9h3+&-EsCln!v{qjpOC3)&`2+{q-0yHQX(c>l1+t`M5~~{C{rwPF}Gk+&^4hIc_-oO|5IFE#~ASW&Io3~;^9}YG!R'
    'ySEoUAsl%|Z?UV>T2#Lau<Z7F-M(~MmZRzv9~`bwA6KXQcv?L69D-'
    'q>btA^jop*kXCeWspA3U>)^WhK3+0ZK9my{ClT<shSlC3U|~G)GfQFRhy-fC`rJsgpD&X#YFIx?Q-'
    '+fowFfVs5As02uX0BYl1$_If8yaa7rX_Oy*@~+xIH4Xql5&7ljYw*0X~`@mx<6P?rMJvtc6e@h+O)Af2VY6)l()K~XA5XNF`q7Sw'
    'RTe%xQ%Ub??FU_J(<Zq`O|eevdb(i*M<Xg$UOlsLHrMdh>C;X=^yAHi&Suk!(X`W>n>h=X4WLgMuYeeAL1Xi2VkPd`Z2-'
    '*$t3o>k&D$Jc2~tx+~MnxjtJ;4H&nRv0IAgAwle7DhoAv=ra%JdaIkN~MAz9387D!$cdbraV58F1d%9&SkUhu_J`rNRLay9}<gXx'
    'mCXzGaj>o#EMc;D6p!=O8TM<Bh;7t6L_#+b-tJkJDyQyO_^-'
    '~_X5l??5;%3>z$Z>(uEX<)?^hgZaR~W`l^M+O1p$`Ij=T`P@%t23cS^Amq{I^Nk2$2VEF<14H}qu8TbKyoubZHlOqCix^#7;vnXi'
    '0e&i(-$32G8-1YhY`qwRbG2~r>tM#)fMJ!AVeJ9{!B=?UAw3$$QA!(UR5T$Aww9I~~#T=NMK1%#e=)M?DU4;vn9)e5K-'
    'iz+WY}ch2moKPXOEK((HS@e?4rJ&a&`p^}pAXu7J83Zkd7*N~!o{U6dYz&y=IZnEJ+o<sQ@vcYN%o6wW4VeXzkEmxhcRTKj)MYS%'
    ';f?Rb=zhY2`waDGgzabtE_3DmZxeZgUB~$+sTqFN`^4jwo@!gBZe-sB}*)TZD+$LQL|Y|EfK41mo;0J7LX7Bj+NIi`+AIJCkomCP'
    'BB)H*Z~?Tfp5n(CPlH>a_6IwDw`e*jDA7POeR*^Dfo{Rr1Uxs`@T*Az|WZ>bwe9cH&j(Kj2X9EPm+@-'
    'g)E|~)AY#cqK@_93Nq;uIi?dx1JzH$4X4R&AKcHx!Utb`0?$I=PwM@~Glm55lxaZ&r}vhJ%6D8#EX;4jF#W-'
    'JnBSl(;%Gs*WJk^+v5yc*29`rY4G6*(^Z637`^pf*THJG1Z=tggRfZKU@3d}<1wlf7PSud5OmWVGTAQ7(^2@>fCs{7E><1q4`((H'
    '+!j<SIIx65FpAo0|2(&90(!KFl^&`sm$ejirmbsfyq3r4h-'
    '|EuN${KTbcWafAVDyIrBan`=itpNEB7>=YbK!h$9<6;nS^ZRF`SHasFWzKmrpC`N-'
    'b9}Cm@ys0voi`?h&A(OZSOvBAI~hCf&Vlj@Cii}KLdD?Q21r!EdmMjDNQy&P88_PuP%Od@smM@XI!qO`8}~QmkXDw;5)x%*AJbXw'
    '{2qi3kH>s>A^^NZk|L~!(k;LzT4#mnmgzuC3lgfe>XM{WA5W=t1&%J=CFDRSGN<50?X7D%k^Rq7v(C#S0C2ZxVl}DDhG&npH(5_>'
    'MJ4nSV}kYYzI1eJs_m)2X(B^-W*pKy$do^3j7bV^y^&{wPfttUAjW{%KG9f<|=eA72fzFRsL?WVQQ-'
    'G0RBF%)7ka3CV6`yFO_+{#LKFnXuKs03u0c!RoLt?7Q?#qO17oz8eaQa17_0ptcuPATIG_8GcxK<k<yTd&hy#ubf^;cP*!KW|FQy'
    'zuDBpvGuDxb3CZ>*vu_K%E9FLj{UCChWW;WrNPGP>Kicc;Wjq$kWZ81cWCk;H6Ct5J2Zf{+F3B?)96zq%#`^Kywey|BHD%|#CT$<'
    '?*Poo!&W`K%PL3ZvJUu>HuI)%W&i3ls>Gr{9xLI=_Y@Ybe_TfWm>tyq6cSSkdL4L@?CzK2F=;0ckbEhOX8l}5u)yFHkxOK8rxxa2'
    'VO7;DgEpJy2-3OKJ!=-3@HLM_C<<7~2!sbRr+F7Yp9z0$?E!{nOeEjI%mic%ec`eU(+RFKkv*aHL)rW@<Ps7c-'
    'XAM(&SlO43PE1K}Y_9G2R^4bGADy<~yaHS=Lf*^G^_}W*eZ6hM_MO9RdFy0b!h3vJKdR$1m>c_owXv-'
    '|UNPW0_<U;HhPD$pE!#UM)?A#H_J(_U{BYm3>+Z?%!KSw9F0bPD2i`q+{vFqHkh?RvXWFOt+9laWZqG;Xb8bE|qPUM!&w}?YyXW@'
    'ZqbBa_^L!%5C!C{xq#$o7ya#D}wI=PHuPM750%xtAthGz`^x%nmq}QBQF^me<L1oD@o>m?lsE^wRg@@szr!eTA+^F=u8=$Loil4X'
    '=H<$&ROjxkUSQiAG#t=d@j9HjUY!EFb36bNSDzt1uIyW#;=b+n@h5VAuy5b4lQdfXPy&5N;A*yhBQBg!$)yF#Vh*?lgy&$uusT!='
    'JmQ=P>wn}VSCbppq1*xnVFXfY`_YO_JeBM=LKcJY+KP4H<pHX8$PZ<lI-{Jz-tMx;k^g1I|dlrJLtwtr#lp8bPPj=GkrlZjZO{~Q'
    'ePRdA-W&VcO-s>69svx3MT2vLGpcv!FvuK!QL6J08CPZfy7}~5M>LzO&nxU6vo0LoBrL6hfNR&YRaGkFa@|jq{-'
    '=gOLhH)z6G>$WwoY-txfm0_Yja?eZ?H`M)BJRzII2zF4VlLjfHMn|^n+i8PXqTE*Fz6dq5+KOf_v^C&JrZv=dq>!CKn^UWn7zn^K'
    '1?12*N-'
    '83`>;#&)|ctprTE=4n?o@q7Fq0&^!cFeHLEnT%hU9y#G$j}M=fGTF=~8Fm^m%ENa~E2H(mnYBMIy?EBthIe|KkX9MW{y*h^nDQ{V'
    'b+(@h!}u$rW1p(RO4cDx^kSkEnaucEHaHtXA9N=GG<Bv#ubtYPTGBnq+0hD3woy<(P%at1#O%KdH=iXlAOf<H&Q2Zy`&`|P#~2Mf'
    '6f52G2$su;A~Y<^H0K=^uaTJ(YVhQJBwaJE<VT|4n7(Cj3qPNP9Ah@2>J+F@-'
    '@HwleNB!$ryr)?h$jQp0Wit@NpGb4eJOr7>V<xl(x{*L8-'
    'iaL^l06wMhO6bS0lKcCVCNjNF!Cy$Dl<L!3qD_xFMX|bq3twBX2dUI>PpzRTH$lyH;F=APr{Q4eA%v}^u|&nmj=6#kSEVh8MNtz~'
    'QJ1vwA#6(%OR6pltSyu@R*?mT1@*yXCCRb{-5_eg$f*7PE$RyR;%O;IeLyi78&?2rs}w*-WQt-'
    'P?Cdj|Brq?n!h5&D6p35E#M~o6NZQPb(`>)W?A#k5CPJEexCgU@1-'
    'xQxvQCBb9P#t3d4E_0Qk67SE2!Go_a|9`p<7akH4H;$6{6~_ZYwqm3YMm;C1MwpLROjb-NhR)ZNEXoWftN^90Vr>PK8UfW|}6DOl'
    'T}LnUP?G*@}^d0~~RYS9i{cO>^sFK!K{g*yv#B=zpLr^2n$E_xSa_&fj<58H5YRs%&7k#$bl~`*Mh}i`uf&L@j#7EcZMlqE^DFNf'
    ')Xw@D}Wh&H8x)0yo*ad%JtxfU!6fFmCt_3<-<EILt!4=S3ixk8y$1tDnS3#p}II#9q_Nlk-'
    '=m3VO%P>ss?m4j)<pAs!4uqo8Ysq88W_;)ONGVKL5Un@F^RK)F~NuwXsaS|*E}QBK=j5dHIaozKA@>c$%nnlN0Mhm9d0dEfP>DDt'
    '=p4~jlV(pU^)iglF4gGf1J;lb;s>+<{CMM){vf~ZpT$Z3&oTr_NUI+R;I3{`2h!)ncp@95M&O=73BXSfGe7P*SNw+}#_{N+FnI4('
    'aQcK)_^=k(Iz7_~9p18dBfBA|0wfn74fg)P7lqypy9?e>`v$Dlg$;6HqauE)<(q@`dO>ztC<N}%4DMOZ3}My?e$Dc8lAH0m)BaOA'
    'w8In?!hYoxA{M#2#>E_rHPa;hDcX1MTzRJwH6j?f7&=)7VPxm?y|MX_y!fR=StwoOwcmSHbA+TZPE?^EaS`#sjaIXMw*(geA9LP0'
    'sB7^u|F7hzpnJA>U$%$?V(%PRe78Zeop4$01XvklLK2#B>P@a+LWV;_qOCO%(KRVk;MewXybg$uaiZZu`Zm_KF3$jm~X=5>7+y6+'
    'e0Yls6X-%_%aPdd-zz8$ePJy{W`J_^Q_ZCX{cDCxz3REn~wCH0Y@b6<YAxq4ezD=e)n>#{5@3+uY9i-'
    'sZS@`|j>>&u08MYz`bd^E|7nVT?UB;PE1DayHOH-pWZD_Ug+MhZQ~ji^Fw;yM;{7;l?e)-'
    '~*(ar)dL9tkQ)S5azbb04kI6EQRV9`WTeB07=q^&8Xy(tegfk=Ag0xKg=ZoN66k!y>S3y2K2+1u!UxGuf~V3c{>{TBW3M=9*e_P!'
    '%6mL8~BP6LXY%#I<SG;vP%w$jaN>GnX6C;V@m&saH75;>(XzWv|j&=1)%=&04!*p0?CxK3$(KiJq!IG9fyV)I`5AmW6_#!Ut7W46'
    '!iY4JL~=Xke1Ys-'
    '~#0N=Y<W!_;(EHdLaSLP3|LMKW>51AM2tz%crGNh0xi;lBMMU8tCn8tpISe0R+z3Hf+q#>}0*+WAuF_r3B+@bsU6QTzo13o7O!ef'
    'm;zl6`v3LB6tdp<7B+5f=dHe4S#U3W*h=kC&!{!NiEb>i4;@`5Mf0flsqE=SpqZt*DhEe;TP5Ib7?sTZHRIF-vAChPkhqf!l_^+a'
    '~QJ=)GPd?6k0Qg&v=s366T_aOp6Fg@aXH-V#v04WW0}lzYSw#!M1P?e1hRXUylLbuE<xAFDn=r*}VwlVI>;LeXY&%nPBVH-^X-'
    'XK3o!JZ~zlZpOwib?^}GI7!eLrVq|+c3OxGfLTACbDkv4hAHQ>XciwP#JA5n|Jl#pqCC@ar6`zj<~ik?1}%YA^vex$Yw-'
    'b|kHRhgXma_wxfSjvq29MTRa0|KxbFs8{?K`k0V7UjB|%V`zuH*cXV$ltR(dy&90AlF5TC}jy^wRl0{TQ>GpH9k4!CfBCDX_la12'
    '^z#UEuA9&rw0v&=?ak7y`Q`on8p4=D@UHrz_!VRn+)Op(WqntOGt+vFzTr&6IPNw9Q^>I8nUf-R_$LUdLHq01^#slb**Qew-Zs>z'
    'Z}G{Y<{sK<SQ#i5fd^7qkUg5D*{y$Y5Mt#p-'
    '6P3xBCIX7#F4x%55+1bEi=mae=KbWyuu45hfaV)yH{c=vqTnWKonTNUN#ZGNdxti6Up2*0OP@A}HDY)9>q3GkzXvfpiev}yZo6cu'
    'F&+o<05UP}9(mzXrRAVS_&`)EZ1wj(DHH2&lV>EcN;Wx%yh7M)6StT6J9_#a^&||ju<SQvN)&-uTujBc}FR0%%u{XX>87-'
    'GBG^UIzG&UCRTzAgQIOQFtN<K1fyL-w}gv{XOdSCL^j`qw74EvdhX$@>PHZ$!;-OmMKUhi`u_ZpacaIG<kB?EP-'
    '3vyTCYq(*qFyj)E=vYl!{JiRqufS;thRpx43;E1U78vh<MHusydrbUc4M9FE_B@GYj|9pVkLmP|2WlW3n4HiJZ$h$ffga#dGmc$}'
    'N-)-'
    'E)zowGfax_%uEF|WYMEY>y$h;oqWi>ZIkQ;@1EmF;H4>Q(`@Dx|t%)b8;5la3WC@!Qx{Jm13s~q$4h|n8j#m<gt55Z=kWQ;OkVMN'
    'Ziow**Mk6GwJI!24YCeu>t6&xRx|duI*D_R2)FoKuWll<}=X5WB1InZ*NODmuNUETz%J|$5RWgK<P7GEoOUS3BDy(TJ7Aul6kwwd'
    'rb-`MwviIlEF`xJ9dZ)YY-'
    '!P+zLk9C_v>Ndn2tQU)0sZyG&xg~*;Iv>_(JK%VcPPE?n(Jf==5niqG=_@CV%2Nvu|A`Cz?lZXO&6sftvEVET|sQ<tQy7FAf2|&F'
    'oYZO!7}DokVVQfr#g19VGcDZFn5`aOC$Fy`Yi_4p=r<)tNDr3tNC4V<SE7t#W28ufD>+aeb_o0aq8`wE9BJlnlbSMeZZtzPldXA|'
    'DQ8y!BPKl=Y!72%=W{B&6PNp<9n&gO~U$1h2Gx8(|ad|W#e5zW6Qjqy4f3~`vzr7RgLj@Y(W-ORghTKv@BK;h{+n7U1k;4R18&-'
    '1=G;8Ns)g^Rw@`SqvUW>Kk;KCIUI_W(D&vfhnq<85Y$kS$ebY+bMmk5?rvj}*Y4&%YBvve*7hl7f08=I+*>+6o{_4W)f$Q&6_j(L'
    'YP#+yy%cU8PcDUf@}M|N@GC<rY|3?mRkeGVmi`MC2Vby<TsOs9V8YAwJp{%Nz2U4PKP@ZASsjBRw6uh-'
    'I*qEIl?U$a&byu8cK#5f<<Y16$IiRd)*o<X1;p|LdrY06thG%K92d*h?weps^tfi|wg5JbrUB7iV?tN|4H!ZWNQHReDREuGJgnj4'
    'Iib}nJ%Pr3*l)qviAopsTTUlhgOO45$Z3e^m+>VtC0-'
    'PJB{ONgq;9>;#VQk~VPn5X)<B$13}{ixAfXgjufa{l*zTCD6z_Gql*H7_eE2itEY8%TPZJ+yPL?^bAaIhXC%QAX+qw+=e*oazK*K'
    'yofHOVcG{XMwHFJd?2gI|gJWUVAVY(8pZj&P^WqLre2xg=meg_25-'
    '@(s&6i3=HnLW2pomh24RuEaZURdQwy%NHUqPa;1Ev<*nAatPVH{l8C5@um;^;86efcY>%uKZI+J|Zv<$1$9x*Yp-POL)+(R>$5(x'
    'x;M2@&sMtr?qS+*)}57yE}3wHvI#o2l=}5-BA4l-*xJZ9wnQ=)9)EojkiIQd@ptNS20A5xF#%N|1;>RKmSFKh-'
    '7S<MZ6i=+~>e8&1KUC?3sDe@M(=fy9Fcv+-$<<1=D!`2_EOql$9c`EeKk}r}(fJKS$cw%aj|G#+4hCUWf#-'
    '1kyCZcR4tR(d#|iS$`EalPoBLR1_r9kOZ|Lk7q2AErk%h%vv@P!BSEsR<{I$HDJv%?2@d){)OH@W~jf_`4TaEGzj{;i#NbhO5$eJ'
    'T9SvBeH6@WZ=#8O)vveBne|yg-R|=qW^$N<Ui(b~C`1(R>ug_Pp{gI=`_DViG0-'
    '*6Sm=&`R$UTwxd1AIB84F+!KTffmJ`_#b3SHU_(rUhTNHatJNA_ny?2XnVasp(@mabWRe#f^)fTf<&uVfm9d7R)>}{;=Z?2>)%;l'
    '}6mHW*0+TqgHG&mPr-'
    '_8`h+4SrP>>;O@_cA3{%IUSup73(uM{X~LU?O@gttu%zXe@3Xh?Bu$j8p7IL(mHOM5)G=GooQSwpTdh7T9F9SEfcfp?$Y%$Q-a-H'
    'mR>Zyu^jc8h7rye$zi;5#m($%L~hh-'
    '^5NIN~Q5<rt@nmBfh2tCNw0TUb^CII{ixyFJ!|Fa?ogKuZLtPw`!EO3rV1EQu&=(p<C!x=$_?n1iPDS1b*GOPv}Aj(#o{jywkn$K'
    '0A)SAaZsO&%S!^wPE76q-p=!iAOAM#lpIqYnG*d>LKDB38L{cMaE9ewz0cMTq|mKAV-'
    'S2_2!_wljf$pyP|>l2vbZ}e5{;;QgY+}XYWm$8^_Kx(eM2$*cIV&RkT53U#cS`L!#D9QBrD6X~Mxc01ilqSeO7wiHiA9w%aouQJ('
    'hF<!QH<a=WHI(-HS}cU8H{&dw^ABj)}A<@|*C1@jZ`c@IDmAi+fhBxT>YQ6;4a94rLR@-'
    'EN&JboL<n!QHYK_GKPJ}{uTIuC`^hz=RkIl2SK>9Fg%IOy1JDm4)fw@${whPw)v>fWUoztW0}DFka)R^Ovd(V%4>H3notsZy#E51'
    '_6ce+&nqvNBiEkqP7FHipmLI1R7_mR5az`n(6Lp6<8j`wTry#tglp<xYv=i4|f<_X0R>$#l{Qxk$R)F-FoPuRbhr?>Fs6bN-z_bi'
    'OwMREq=`Xc~tc_6o`)Xv;{_{r$yL!gBo%)U#u{cpwbFES&+}dQ`7BiTNJct}qF~QMrrrw(MxUl&Z8&vQ#4r>p-'
    'BC0+opm$Ck;W%4rgeGI=2(KUl6~V=ZFDyBcb|ITfwKiCVcQ=kEYX;es!Q_1!lw$Mlb&oD0grBSIer@c*)yUxAl6JH*9Vhw{aP?R{'
    'ozZ-08l1939)CT0eV{FgM6=0`-0Y3;LYx?&uF=9mL1^)}?x6;)Arc{#=H_zy<luLM57-'
    '1f@(c}XP?YXV6+B_c*Mq7PkGyApJ=!a+$p2L(Wn*}9wBy3MXljE`BR1hlBG5j87{_7xnwZ-'
    '%8^zXJsg=6vGUwr5V^eZBkC4#45(CU$6}2LL&!oLJ|1QDg;)n*uY_I6)U!%$S0S8BtJpMr9R)(KMusrfH~(D7|%el#>4%Es(UR^f'
    'O91tff_UX3|OaQQ(IT>Nx{4$+=a9cZulZp|F`ePDK;5@g$mPN&+?*Eb8P@YZiIRqRcXuj<F?LnkY)#QnAsOufH2dMSlZE2n~pTMj'
    '!Y4X&eb%FR6YfCdO4HW=5W+1cAJ*?V~!!)!9NrH3NuiHw0MgT*_pab151<pMD#PLPQnfe?`>8mwxHU_wYP|vt+y|Y@xj3w#0m6(-'
    'KmXLaGy~{<zSIg0Uxbdh&5UMkeTYM<a2}j!njzLcd36_DQ!d-'
    'cf+lx6*OT8}3LQkz${jL25M)+jSUz0rSBlgBf|mf#~GMIp6#$hGswl?eho;TY86l*V6xf|KpM@zB^&@P29kHDo<{G5vk7NiESy!a'
    'H2X3HfEM*!Hx$bwT1PGvOy@K$jjMm5C|y>Qgn_nB#~!C70Zk&m^>rP94m<|HgrqKt;;%-'
    '1wvJGNdGoLy|peEQs%ibB9t$!MEv5@_|e8|*>a~k=&nuj>PIB+S*6bn(qi~jV(Rvsb6B)XN!F)?3#;$ZjY`p8^eS?k05kyB#v|g1'
    '8XZ;3rDJhINwPO;RE&0tTy3h&L%J!u-KY!FJj}b(Ls4FLVs*dgI<tel>Qge9L5^n#?zuI=*_*-'
    'jGm&mgCO2c6pL}`7EsT2oxLP(j`J{}exU8`WZJ7wr?cvUQDyPUrNU3Gg_Pi76oe~e@2k$OO&O^@X&S2-'
    's6;XfvLogT8Ssat1c_R}WRzJ5tCdGcsNS0htI8l+yJt2QA>laXWOn&}T!sbItG+C1O7~3$Q7kRM7i<&4slxe^!EGKFb%V(Mfnyed'
    '$$0B2>lFEoYh_?%x&Ip`rnzA8j3KEw$4Zt#Z4?L>xMupqt@%<^GqYGvLKeL=flpa4A@kb^n=WGtP*_@nH>~8X^L&_H%;E<M?&{C}'
    '>d+6U%YLEZBeDfjcrhj_<ePVlm@AY@a>!;J#jWuH7suYR&U{8F(!cOknv$9#YD(vif8ly_(Zb+t!HodKiA<42-'
    'Y4EZ_#t$!7P~B2Bp2wW99L#3bZs8yqJcu5*SRSzu!ewPm73JH*e<Bms?CQBuKr!xT?Ra&%?J>ICoagHID8Vjf+Bo!ViV%&EAA|gV'
    'WQow&G+B19VCh}1!>3*HDS3s-`-!IJMPi)=XW};<<kE07u$EDKZ#IKzN{P|QX9&FhD+-'
    'u{$@mZP(}AT2iWI}BGX~wV=QDP@tlQUd$@kns(V0uGQqh!hPt3pG-'
    'i|LSXTB&kFD2nI)2n)7BBXJulY4g~5_r1E=**~t9}VacqHg(j3@escA(nzHmV2C(51;}dionW5AtfjIkTfbFV>3?uv=CFe7*juy1'
    '9WJ=fID_K(Q=Mc0YAkH5PQzF?o^e>sv;?jVCozrngV7J5)i`*h_jHyNgU$d%2St@tRI@Egu|s-'
    'K!NFV0znVZ;ajT|+=1!0j07L|?HL)yg(diC5!od(A`U8Mnm9aVh76_QB1LP#pxwhwW;Nhpo0+*KK00YrOzL(&@bhNsRbn~v+8u+;'
    'cI`&96D9#>uHnJ9iP02qUnn$953<7+>R^Woo@7Fo*a|CGcA)HVYmK>V+8vyGVSnr9XK^wG%#tr(|KP1rDQA2;ld%X+8th~WC?uUS'
    '`WN;2qSpB%MU+<LGiv61Hz6OJ5{~UfwHO-9E(Yx3NOx^U<S-d;l-'
    'xS_s(w)EG`p@I(&n_P^hLXiUtITjEDKg!X0aFsLTGs`^5rJdJ603BBBuvlu%u-N7b<OSA03XdA;kXa=(dvsE@u#Y-'
    'v*A|njf|jA#e&*wxclV+z90xq~FD6>vyqJ^}E<xmS+{es1CHdX4#|jw7Y23$QYF!MsFZadxjO6$4J1ssack3E?FiAWzb*Jz}^=(|'
    'CXVDny!#?ds%8r@vgb-dG{b0HCfh}%2=0ZVEEM{m5nj=cac%we~5vdFK=GXu^-3k(t=J<1_Lr?GUDc#-w6-'
    '5Advb7J!Qvk*^9W*YGpwQTyisRgvmm-'
    '*8z>Qh+|y08*xny<^BeuAC+CU5H!U(uCgPrIz6{Ki*#IFfOLHDg`ymRHJm4DRC76+f)#oya<{;1HCim1ewX6dMwg<0)Zt2X?#{W0'
    'XzfAOH#*36lJ=NIwj0sriIJ4pw~$>np;CPbV8u&6XjMQ|dZ`W&@7qK!hH!6bswDP%D!E1l+U?H_3*QY2;|K~i#y}VyvMmdP0ow~e'
    '(>T6mk7Xz3=^6@>`nV`iz?R*qjj-HPF#*Ifa_y_RYNI;2)fRb93{_*EYSW7qR;uVagX|z?6j@S^DZU(4gf6YvK{De`N9p(tMURy1'
    '&0i{i-RrjOrOO9Dd;L9H<{v4a(-'
    'raaM4Bo(IdVrm?i{uhHM_)9%8)hG4ifN$rzpq;<lA1W4R9{A5XiRa#<Bgobfo48+7;zUO)~Ng#6hz7O-'
    'IJ3J8V}plkh0QI0uLxMHa^c8ks?&qGK-+i#+n+G`O<aZ-;%lE&lWH62|syp^t>dfg7JFCvJgCcTp<Hm$#P-'
    '%UGmvd0@4Jk(E6m3KhsAdS>9;CSx>-'
    'MTVhl^osl}J2%o@HG0v~e;g(h_8gN84dT3j6HZ}2PxW^AZj#C>al0^E4)qr5#G|Ws2FEU?=o*jrLimo}8=qq`8Fwcqn1ybX4oVti'
    'FN&Kf#n(1h7d6S(HYe792l+ynFo+$1OprO+0pYYTN*^wsHVlTRD4?Fn@1Z^-cR&TDhs40-k!fO7^TsOCRp)BW-'
    '%$wx3)LEu#HoU;WF|#qgV(Xi8;m9^3PX;t7^JW!!zx%e6;@Vx4!xDrU-'
    '*LZs?ZP~;DjRQ_A9#311+UcmM3T_W7C^)aRaq|V*HJO?1L@yeJ&SW*>2Y@$jPlmXN#+eMlMdYnE`D7WY8I1!S*7Epho<DfFqiV`X'
    '3Pd)yZrKb)U3AEl-D!VUGI;dz%Zu9JAD+9*`J;c&84T-'
    '29mOEzF`uAl|6sxPF@UEsM~{4sqn((KxXOj_pzt@h+UHM7_IpVwk2TE^tN5Aqts6Ne$gHF3Nf9yfStie~#IbEYmfh{oGf`gdMINx'
    '_&3H>0^oigoxxA!ewNY<;1z<C%e3#8CYUDG6O>;7b^%;iny?%%Cf2$46B(sBMPd@AW1@uB(X?9yrh$5ce$v+z_i*V_E9Q!5Zg@<3'
    '7_OH8|_;tCUch)?P_3m+J1XtuGORMS<`L2>rG%^+weiea-'
    '@wmt4__LZQH}9`HG<Y(89sc9^q7}EQ4cL7PV*%rBTay6bKCm^}GRh8F@&&%tacHQ1BPpejD3}@ldygmW*Roho>nWMmdYpJ2$@qj3'
    '%TR-W^YaC9WE$IB2CI$4dpE!Y91sZfL*g;!@T3i~x54>#$<@-'
    'OvRJbkKc@+;armV9T7es2iQmh|hL=_arLG=8LiT=hlF;Mbv<&bRYm)4^^drSeplqVMpK?c>PTrxON9+aM=&{6v3bTbJFdgs`$I~H'
    'a;o6v$9hCi+2}TTv}bH(<Lv-'
    't&<t2E{l0Bt+eg@2@S&iaPX>3s)=iNqG4&Y#Q~`kU&(jPq%Ln(dap}No@CGuHsl|0qp6;Haa(o*%K`nbNj6NbQ1On3PT^)k;<<0n'
    'n&xLi;+I7$gH3+0PMV*rQ#*YoYu!lYb#`Dal7<ID=Ahhgd>uLEFmxzeg43s5meh!;bb5YRkCYfHy87b6M2$;BGu49Xz%ZGF*KoHJ'
    '8ckf<`hWg0=-^plQ_oz0+=o1SWW$Q<B+};8M&$YWi!L(Z-'
    'X9x*@kr!(j+0oCUBX8FF&(>qr0dz236phj`!JC}im5x`CZgBR(;uSTOzFfnhzZ*-t)V_}3w;RHCa-'
    '@$bpxqT_vd3pC&Jvc4yWYG9-6+-'
    'T>9+_rux+F;a|Zwy>IH%qo%|HwToq!9Dpu_Z%?PSbZ*0#en*BQaYUIZEae)@<tqb?%Zp;Js0x`Jm>m?h{GQ#f)KEW(^y8-'
    '>{SqC6({ctizK$ra$iFXdK2IWO-'
    '=R$4zHP=QAl9L4x4La`hTokbDyM>$UDPs|twY<eiM`$PX<(VY$~c9#3EP)M6a4qrAB;$Z$7yhx5<PXgtPdo^h>Ph5jkv6#M>(y)z'
    'Mb!Q>H78bT&4ijYBk?$;r^0I%+>SK>cRTT)7ABrqw~Gp^|9bdeD%0uihQaRKrmK4*rgGQb}BF(PUn!Etss&Sz;Q-'
    '&%+quwSY@ayVOTG`p{_*k!i@+lPBB#fm2CL~%*=l_erNGGYuc7wkc@PG`lY*Kxr|=-'
    'q2KK^L9v;<_e#ueS*ZqtIO{Y<mH4PJF3Zdy)nF!z`JH+wfP`7a_06tBR{z0t7^Tu#k(UI+R3$-'
    '09A^oJfK8p_c@~Qr2<<Hk^Q6mj4Vk_d%b-'
    '#BHt3NZjkY^tM46mtdG!seqnWjYX4lc=^$>P!uVs6seH643Zb_I)=0xTsXiS!XB4Y0*nO*>@1iE6$bYx;X`Qj3=r{{J<DOU_}M8E'
    'g?KU0N*KTaWW&s_P~LJH)gO8Ci=7VwZirJnoCQD{kxxyeW;kc4Ph<|@j2e+b8W{Z}_%0Um^^OHvrhX9?kjL7FI`ZN){Xym||}^+l'
    '+1$gIHKW>!!PPDc_aTdHibk|r6V#EY7Qbf^r6{92w_;Sh4{sY!uLO$yUZ^IR6#${>J6$=_$xy2kA$2;V2BBD-wsIyrmgX?XZzXI}'
    'ta9|JXfdL&<%oDiIH_D%DtE9akyw(L%6F9=&SW0@4v18hF=<#0DZp`8Mz6+%>#X6B_a!RcSQIc##@h?(@w9ukucL4nx7mIcWwDzK'
    'a-D3k*Iz>&GSbWCKlMD6zNQGUMPa{6APGsMAa-HJzUHw3^iTlvdeQ!*8&fsg`BgfyLAdIvb@C>{9F8{%~w;0B5nN;vX0$%gtyt?V'
    '}%1w|y^0=zW&J1#E&2jcF0`uc;nsKp-'
    'O(uN&2aTuLrti+!iEAdwaPMI@5X9fH#4dggD=+_&><zOvY;|yK11T16T;$>41O{8;3l4V&@P+er%EAq3XGxwXcrpnKUg#u8I^hF$'
    '$otvTHSf!v0MO2`B)C`~yGp5p+O@Js?I<z(A(kTq0nU0jthawCk<OSV<BqpFX5TuaRvJ|^7u|CLr>_MbvTfVff;=d@T4h?A{UDP?'
    'HF7udGOijkJ!ifgbkgjQhq{%XCnu@?1-%zmI<LhRflUO$T71k-'
    'QaHYppEZcD^mvw>v25&T@f1F00BmZ<mx6YPjxz3fzA#9l#F1fF`#C+Wi2NrgqW5+@18H^ayW$YpPMu)l)19RJr57}BP#@k;<LurE'
    'p)Sf<TW1#AVW^+BhJA_jStRV2b%w;C?S(V(f#j=cLauOpdy38O>kQkOTElCy>QA4Oeh2JEQia0vLqVm4=5V`fpGrCv5auWwG@<1M'
    'B7}AfNeX{9*&Tg47zN|P!gPv+`N5GyD^xGY5G9BGx%Z<cfkKXU&7mvuE_f~dIZPPe<&cA3JVLjaNTMb@WzuFR5pTUje_3BEna>O1'
    '79cwMzf3CKBob^;E*S&C`AHG;Q*$Lf1d&XXFT=tB&yWxxWqw30WLCPfiqmW@%6a-{RGJyjbq;et0KoZBj9)AoGmZ`Gun=s--juR?'
    '9v7)gROQ~>({9!2^QWb{PWRuYagJTR{6&Y0#bRHv%L%dXRugQX|keN#+wuh`pf-'
    'G>7B*8eT5G#+pk_Gm1*@92pJIA0%N$)SMA!g#<HRZ{Vr>@7Hej7i^J2UA=koro;YV{}`HW*Cw>UnLeUy-'
    '5v`mf0t{%f+Rg5bl;KOd#OBazUVip6v@12u`{f2ZHFr|XB__TD0G1!J}l7@0{?;J@hN{L4TMyX~eOCWC;pW&k&8K6eVB*VEWAS&;'
    '?gicyf9;rPk`YwGx>eL;-3whn4t=)$9C;+Dj>P~<CQHa?H+$KTxi`sULyKY@5V{cb0+*hTOY3NRF7)Yn=7WJQTcnF$-'
    'xbm!260k)842+CMaU1GIQFE}zSH$)~?^IFo>{@d5@Qv||y$=db-=$3u{`oF+3S9)h{qxNnog<cz8YJy2R-'
    'mwTUfHHk_NY5Psoa~C;P#Dx^P!RZ+d3**Mtx5&Y7+T*D9Vm+<c7Lf1Caj<g?N>6=!g+6l*w*Z=!r783aF(D-'
    'oTf?`X_~3XrmC3|$IH54^7#T+Wd3PGz4`3|+FZUc=|6)A?MAH>>s1aHIIfJ1rccIGv?CccdlNWf*@Zb`S+-~*k6T09W<yzKK-'
    'z8%ghs?Y#E=B?%<0PvrE&LAXO3_anYa7is6=vN!WS7<sBj9$3alz=Tm)T#ImPe!k&1kWEIlI2Hgg0H=(vw)p*~+QN<eI-'
    '0w#Ze{nC=tEi}>^he;EvOsU?|#H=~oQ@HBddf-'
    'Q0>kxZkcaS@p#S29bC?aX(bw>EtiK_8|fmGo&ZtzydKts#W)zHw~r(_}f;b0N_ki7rjlcnqjgILmld6<&fj5>zxkcBxwwin>W<f_'
    '&|y})n#PC05<7{?Frrd%ZpZKLoUY#q7$i_D!<h+7kzm(831h&;ld-'
    'F!4;a$ShJb+mB~fh(1$qm1VszKn{(u?{#8VDcN(JjT@uDwLQn_dRHI!?$9?tn?0`USe9KS1HzyVIY@dwK8PY#4@MyDeMiGE4#LKx'
    '*6|IWHLk20tW&wh+2$1p!^Xgo)$~HwQ=vD9yV;RQpK*09KW)Kf;O25n#6ILR*aGr$~5Bh%(UymPH$8*lM9(}^J6-oe-CB1H=iXUD'
    '}bjb6Bp0R<R^YTdVsH+9`5CgaFQOu-28}66-'
    'oJ&sADT*5p*yUh|$+VZ#GZU+RAQqJz{F&G;NHjiQ4P5)?|{aDY0*%N|Xc_d){}yPEWND=K|5Xp?YUqfLVad7V$`-'
    'YR<V#AM%}%)39kBSPiwB$Y{2ZGfD(|g9c?2H6r8m!2r*<wjgIy9296lCIh4&Q#|1(H-8#o1zLDScLX2ut@H^Gk6L-'
    '3PPlu?N?=e3l%b|hjJS{fa^~x6b&1<H&geDJEsX2#mt0MM{=fe9fBiRzNF;8QtUMo#7*=|?oVtFZSST;c)v&x^98~g?n_rB)VX-'
    'W!#3<y;a$Kks1id+Avb|PvR*Rgr_9Yrtjz&U{k2!uxGky?Vhf<82S9F~QZPu>_Hw|lnAeT9XFY`kdP6}DNdu46z+tV4CGnKV--v&'
    'UVeJ`Sbomw|aE*`ZDX|p{2=3j4qRgMIeKBNj0r2mvO_VxE+!2jd8G3cOf2h96HyswaKYZCc3T@y)z9PeM=D;2_u)4@R`R!us^HgT'
    '|m2EZPw#7*u51Cf<m=+hymV?@W!{2pl=1T5uz;%ESEczN@CGC_PlVeyQv;s=e2qN=QPuZgNSFX=Ui>D3%hN~ZD00eQgre8<0~<yK'
    'z<Gs0JtacP)SC)ST2x^{qKhfLrXUHzBi*7&CP%>&<=$HJfd^5md^9Fgn$|0$~c8)uUo#7mmpmf!I(<!z;>*(Y5c)x|lCUnUS2j{-'
    'rI%`5bKNaFaVyJ|cKF^LuIaPMSgq#@R$33KXz80|9dzQ<|uEtM4tsGv?F<&dl6V1xjl3H^>5=c1JjuxoeSgts&xZfg(8dZ7r7w#o'
    '^QI|{nE3QkIRkir|K=MGU4(k#^XTf)8>&~l>j3ibxwJmK<0n;%R*QDVtzQ0F;L6jh1OMmSg|tEi&IG9prCM&!s}s)i85>XxMOhJ<'
    'CT<w7_pkQ04L{qC0#M2ku$en%CQzP|Y!*pka^vOqWk3LKNpDs|8EGqAwR*dYwHLsmT7#bY_Vf!%?~zLtYJ-'
    '6Bn{O~2F3U`k7)J{z>r{Cdts$OGwLU2r?|SG)WRz}F$vl?ZlDFQldyEsC#Z7f5>J1{^EX9#cBRLA%>(`n}<!RLY7_*4VNrzsIqX6'
    'mk1T@Wnj1(AC{R8g|S`4Py>7SS8?rTMFh>(_}>6G#F8pHAYiZi9s4fyd+uI@EjPMgPg91%1)<<X=?}VbUl>DJh%)8ojbZtrD-'
    '>sMG<`NMfIKY2tK1S(7Xh;AI9^?@8gP!q!0Qr6;%Es_!e4<i%KEhs7PEJO(9O6`ktmLN@eYUIr77KT4r~t2rdeuAPD>vG8scamcc'
    'T-E{KdMs{(_7*h@ktX9@}uF)zQBlco9#8eVxdAo7|{<Uri{rDbjdOrA@f<GG@G+h*YV#8s*y3(xIx4cgWqO$DBvoBO!a$}6hAT-x'
    'h)W|lcPj^FJR6+ru!o8KjUkZuFq57Qe#j_3+Owib24k6yq3`mcas9?I3nB*aUkcfJ4mdpCcAoEmZbNkbUOUyW#*Bd9}IwtUa;1W`'
    '7XzC~jDdUds)QIk3)g++#*--'
    '?j~(`#zQN(;e|Tkic*QSVZ>ovOg+=2qZ~qH<@`Us6wAlSj7I!kWmYANUQ=$GO9VY088x5Dp#P%NSq6)<$i7F}jD8KxrRR0z052lX'
    'ynt^^IHdxXn1ws(|Qe479oV#p}NzbL)S(B_%f}sgL8eq5p)%&sXd{`^nQ2?wP$)ebUr74fwo$e7()>+E27HY1B5V+w%5BL)^L8?$'
    '`PvzgHE--RgF@?VVhoKY!9Z=TEvOv}tiY>^h;oxnb;FA9rij75{{Hy62mkVDwk_PO2+cwW@fz*I#{(PDOrqEo|VmGnRbrn-'
    '{)RI}|UU9<FYkpY8@aciF35koIfvv)(vxo&Ndhc@J+~_V$j}$+=gbpFKZt40p6`w<`9x?MvG{bz0B)UH|M<>Ykrok}tG<wR_ZnFG'
    '#-'
    'ds*~RL<N|GObanS6gk#U2H!rs@{HxuIXIHyxEpBgZrEfhe^Jk5<>P~mNTCX#nx^kunt;5xh`fP8nx%<Mf_N0Sn@}Xz9aMQ@!<8Qt'
    'MRuD)9$6~~Tj-|KDEgyS!W7y|c$#QQSb?AeUot(dOMS-pr9WeDqr;_5d$-rS|R8qx<E>e1bN6K$JOD1_qB90-'
    'SZ50U?R(Ok57)=#5M${~h(J-'
    'em3a4tk%p*m>=3B*!BHa9hT1uZsD;b$z;rAcNcvez|kskPn!kWuI@yKix>+cwg2}_K~42GHA_;g_f@fBUIaI7GU<e!Qmuxt@l$$!'
    '`)uLKx)k6W}RF&2Z1wjQ9~@B{3ak)vorn`V51Je_!`=XTrz6wM-vZrxGK!o2l;;_t;psijrYwQXEFrT<K~-'
    'P&+S?gG^mg)<qkV*@rHU&dWV$EuXVc_KPyz~(G=N4jI7@K{9SQ+B#n-Jl-'
    '<dJ3`6cjyTROhQb_!9DDh_+&vmc#JGOc76ouomVpLHoCNkztTM17y0V*BI=}*-LVpPNalVz<Px$#oLsp-zLDdnixwGlTa#nt_NjN'
    'WI($WIw!Vs>e<LNWUsFr`Gf;z1t`{^9L{<thRnygKXR=+y1Y!>P=ni0ft@a&g0ap7uM9{oeM(#P8|1}2f<~Usg_KpNjSC=aau9#S'
    'oc)?T@K@gEhtVx3y0;Zx`th6i%&&Pnqg(seLcbIW#!Whv8y~}`!{hW!~n;_b;XuSdDn({5Z8@LpnRuAn8Tajg%STUNGXJtNtGXut'
    'O70x{+6C!Au%FkxUyJG-RqW=irp2a&ozyI7pM*YySO&l{MkqL9*O2iP3n`BHXEFzNP<}5+sL(GN(A9+cpq4EX8A+lIsSch+1vMfO'
    'z$wcIpc?Hb&6K9MFH0R5iP2NSlV44lOZce8qq$}iI`SYUyX|^k02&QFFAqF}ISwz6mm(^HtCZ+{$IhwW0mt={LK({c@z^67Xq$k&'
    'P0gz=?EVlBEHTD}CM}MpIca{0Z8utyAg%7LIZ;}3{yI0qV4TKv@5pVwN=9kPQ8V~h|so^FgSaOAI7<kh27b|#Zu@rTGx_+2Eq>dv'
    'iM`Wwy=8psL`)`OD@lm8+IfTXkoc#0an|~NbLiMoj5QiC@!l*thdGmvgRZyysL7^Kg31K>{9i&TnL2@o}RX3n7XDkSRYm?89kZ=J'
    'ahWm&LZ-xxQxWqlYXv&LszZj&EVpcb>GE=}wWuA~UnyZy{7urWL3-L;Ab$fmHD6i<z-'
    'E$K$kvbm@I?Q<K`moVL0vJIjU?_(#6`W|2Wx{}}wy<(_S>brCqKa%qSz4nsTO@WCPGUYSOEf81Zr$_p&jkSH?*U^g1FU$<eNU(sp'
    'scT@HFA!0odBG4qCkLbT-5fy+b(tByTr4#jTm)V^&No1+i4Epv0}F%KITD*9S5R>L-2m2<C-'
    'B$ogBxpIN`lo=cgEm4!u}<Z!Wqu<x#Me%joD34$h~E+QSKYD*%8iWnL7^qEgo4YXx(XQhv~G;)Ls4kh=9W_u<Eouz&pn8hnNj_1C'
    'xc85AkYXIQT10e<S~&dSm8H1KvIAgY_64l6A`DgDJQNhG73;S?6hC29!ZzketREF-'
    'Z=D1<PVTw9bMbZS`Xk?Dy67Y)dHw)dz@4EmBf1V9fB>_MFW9Cw>D1p^VB2AsA$k8y)|<WNQl6F`zua4-'
    '!lY{^+D01~NrvIj|sdpE>E2vw4}fjCW(D3X|_nK*?LRGHUACAaqY%|DSb`a`mMlTJDkc$<vjjBevW`^F}M{2h7yyZEwn<_E3P7F3'
    'XruNz~NaDyI2Yt3gDLD?O0^Hxfdw9~{cF{XyQl4eL$_cJP!T2@x9MrO}1L8CBDdmHQ4{3(r#>!42L@=|0z`F_#8S?>J`VvY~m0r_'
    'QDpCTV1D3x0nOSxk0u_nq9Wu~H^<_Tf3mCmr$0y-'
    'W&)ImX5cFnNdN1lnVqCDth+kB*$mVgCI=QKgER12A$teL8$8?4TWtRO2`S5(lw<aj~jcwS(luEbCxtnh8`ks!R?e8h9|+X1#7(Vg'
    '|svx#Hhsr%mYCG9`G`I!9vDB;GBmHF~xWxkx4FYFU#A1FF+i0LxPH|T_|a?1w|S1N8lpaXgc)VavZb&eGkkyTYSGlP#*R#OB`WUy'
    '+9jHqZDqbsb&C_GXPmN!{znF_xu`TAx*ZUN7UVwK;g&kK}ErBwDMdOhOU>ye0UG^Y~f%3~OnMGZp_SzXs#4bK%@W!T#0kbMXC-'
    '``Rv@bd}mb<pqw6Oi2#nT&WxWbiypo%IHBmWOHknEA|tZDs5>DESLquA)_nBRCsRN5`D1zGuclD3Sgc+33=3846^>eFd<m%#v+F4'
    'dhY1WjZY`-'
    'tqxzj_6Cp$g2!owhiBD&D6S&53rzJ0nE?T7MWp(#9^ojL*&+0DY;*;im?;bzen2e`w7*GY^g`5HJ;nLJsl!$bK@?Q2^(o#1pb&ye'
    '{Yw`63|Z&K?<UvX<*<6726@+2bphCMN$NT6;xj3$i_NI<X*wA@@RYA*07k5EiGcp`6bn!do}!8eMC%wIPm23-'
    's3n$TA0c!^!wfG+&z2M_gf{u+aYd$*Gv~DGJ`9;$3dQ?cm>L8GayqOq-hS35nwY-o|Kt~r0wPr`7tw@{DN-'
    'N?f}2Vk`B!<RY^mVzXj8I_}q{k@a3NGc&Oa*+m(ZExMg>k+Tqh&*3I9=#j`-CLoNx#DX-$??+Z$jyAaZvxOm`Dg6rJ|-'
    '&;@>jlV5$HaLIY0`RG@ySaO@w|3(0u08A5+!MQY^u(@RtY7V|ZP@4Txm&wvUeu1Z#hSexZnvCg+ZR4*vm)(Wtn<5vqEzdP{o0WM7'
    'dm-%H~`w-x5pPH3&F!X1x(+bMfG^?Z0_+46o_}}>&*hk#Gtah5>31l;ty$XVO+~TN3deZ1Rjyg6LZ79#&z-'
    ')uE@_Yu_v+>Q>Yjw5_oJ$B9BCcWetPJhNzjc#Ns8Hp=#jVR#D*irCk7vCy;OkL(4iGKdVf1v}++O-'
    '2bOjm$$y9kH}O3H6<U=DdP(W(R~@k1xw`aKBE!REErHH0#=2N-=lcj_e4%Cl-'
    'U2UjbWM}A5{qhPvcl+UP}J%>Vk<Y4H#=y&SpMGre>O=#R#ly5f9BW7^Go=(KS_+bXK#pWmGg{4=rLMo?RELX*tTx40@fq$`_~H8>'
    '7r#e^6SW_B8^MkvHEWH}$yph?7ND=7>A2sERT-0U6gU#UzJULuL+#cuPDlktfsR^Td~yEZCgaRj2R<lH)_8>HE%-'
    'b56_^SSC}>mp7loTYz$+g{T9Em!4n_yzN~)>tgJUa<IyrSidAbF4B0UYRZ*pE-'
    '9@d$02k4^raF|1A5#jry>g{VU8CiSyg$%FjbC|Sy_^0-'
    'ZBJL5V5%|5@JFrK4XTStrO33i+K<CoSpk6>6?F`yzifsUVo<)>Apom!H~29B5YvB`5GpY*WbT2+)r8z?sq4JIjq7;P_8Tkx8#&XL'
    '%{&;RT)zh6^8U1#1I!0GX{$|3#*o{%gXH^_U^%xd8Nrxs?70rYXv4VZG)^8Vj-(OO|vynU}9p?A~I}e&`i-'
    '37EP$>(A3492TeBAC}F-qYk+1lRInA~2e-y0`GHM~RA?}3X>`)qJ@3UQooQ!9%UJUAGjE>4empN?88V0$32-w9b;yE7T<QAY(-'
    '@s!o!C-'
    'WT)v8|8tS7K@g1(4Uca>K_sBZzoAZ%BE*v%n`?)J53HR+;+2OfJk_VWQX$3m4lD&Ta)=&v${(O56>De8h*|4)7{ix2z@tL%`@Ph#'
    'H4p4g>hL<GO6NNdXdiSj2kXo%HNr%WYiEs!rg&lzHbf(V6Jxth9Em#KPd$higl^z<+=Mn+~nQ@x2sQ@5}IHnLKEsZTzz1Z1U6IkW'
    'o`AN9ByRJ2ZQ~&8%{j|}0rX8%hPQSP9`nqt2TN|tO#;#@=#~roCSqI0B&a-FBe%k{wQQ%e@Gnp!&pbRFj=otTMB%8%-'
    'tqDUk!;s*KE5}r2%t#dt^8FeG+!h}5t?jL?AMBRach;*%2iw)s>dx`{;S4!6I(cS@vM!M#eo2WT{s86Z<(rRheli7r(y~4OnpknY'
    '`>WNPN51%=GwnuzJ)>FLpD4IZ=9?_qsO`6xa))CyL{4A$V>*rfF=iK-'
    '=LbjET!23RPGwVuCoV;bD5GWg&c#!z7?5sBmbvJ0@nz82G3eg1-oG8Q<6U&YHHxj-pHlFxv64{9KSS-'
    '3nQw4@vapq*Z^sPH$m=tJ*@WJ+oJs_FUwJz>CC*<=8-'
    'iSIfo=^kwRYgUzIj2HGvbjTqfcy$xQCBy_+=yGPo1u=rx9hz3$|c45Pla`rE`sRyF<)=rbU~fB_H|UkxArJ8ak&-'
    '>8qHkX#_4Bgo(%{7|Os3BU9#;B9zV6j}P|tS4#Uk$A`3tPM%EyIfU{WO<Vw!H&LuOaB;i|HJjwL51>~(YM2LT(4_)NG3s)L?Pk%2'
    '5zexZ=tS~MX9Xq((~KtMQ@Bn~YG9|5c|Dw=?XC}-<hbft*Y#7AylqISAW%=Lb8l?8@aC)6e?u&`m(-'
    'a3`sTA+2M6UMaQz@)2@2VeYo}yJKZq&DlHcKfklX%@YFt9yQl(UFc6%UVy^CTXcdCA45V-Jw@oV%lJY-BTbKYD23pj>=lR%RtEjy'
    'GcV?p6Gfl(yPG9oAIj3((EW3reRRngE)me0#E^pYz7#%|0{DDdHr;KC?nalWbI_8#cz#k$G7sEC3fv6)X#G(?kEb%PNlgdh+sFo;'
    ')K#?n~9&{+#xESK-;eMp|#e}++$RCS<mkVGKZ1r}YK^gKai2aX<FIcd~-?CA-ooS$5A-'
    '7XZI*G)u57nBXx$$VQEI4!Sw7#$yxDpafwmaYQ`i6xBO5eDFp-'
    '1U8$orkvbpzH`ACY4sclNq0xDZBCp=6?Q;V&A@Z^Jy$IRRFyMyI8)*E^}prJdcjub%BQ%sTCbpM6#^vCXXb+lyyPSG@cU`teO@l2'
    '`m;k6G@6z;S}MDV}%!LB^FDplPyiMrS2hMXSfa!!2aF3wKPoru<f^e+w%tm&hH!?zgvP5{Sth$RQ{P8gJa9Q%onSkiYzksup(<{s'
    'v@(dz#0Jjz+__MG?lX=mh{U<WQBOUNq@Kf@KH4FzTJ7m$+9L$nkaG0g(4#or!k(ai20G5!~7^H(vko+_WZ)=?_Qj7yQdqi+V$D>*'
    '~R+R`B9DCJ34V{M`wI(t#x(2c6NQ90I=;HJ?qwvo?Y%-'
    'th2SMc(n(Nk<Q5~>^nNuWORBJo*k;(&c#aO>H1Y$_fEvU{_3jk9`tqIX>G5qUz5+fwTt!3+HuGq^jE9qsS}=8wc|r>{fe?t9<5x}'
    '`r>76ZM(g_zHw=6UO6ZHiG9dB?9TP^^=@Ch-nCc!L$-'
    'N*bbJ|ZZ(g+#f803WPcF!M(%!DFuA!|bJ^l2!S3BAk$h~xTFOILtIj?GKwFbFQo7|_fy|LRocQ^Wo+;8pL=#pmu5AE>$^b8)FZ*C'
    'o28rObrM=%AmFZIt(58Ao_=iTU<n@(_cDD}-'
    'l6^`N1>49~|H=DXEIXY$5tO>h^z@~X18Jj2ReeQ^<a=>1BuzA9x(_IIiqp{iS>FzP?TR(q(-'
    'ag}x;eIln8N8P#eO)lG&!2BYo5A;nV~_CjUH1Hxh3%u~pJc-'
    '%or1h)VQ+1Px1N=`%WL!5?(@~7X9rK&%iSj%+InN}$>|DeT7u~B`RhiFJFMb0OS&v}>{+TMNt}hqP!klSW30%$MFyXS$%9ucHJ5V'
    'n&5uBH1XhyL&Cki4`!Y(qPuDS?O0g<v#rZx*$ZPmB%Emi%e~!x~^BF&a1UbY7lZgwCte=WXt_Ul*%2nKUPEgbk^Y<Y!T7P!)UvGX'
    '&oQ9v>{B*Rci7A2B_c)d3)B*wqTR3ou;n5hZBZuu_$fY^hl~L0X@5vxgdvgjcXY#KtRA~7oXhR;JuCHw$Zk4w7jt|#MwUv$Sl@#p'
    '*{R%F!Y&7|rhPw)=yxF%Mzcb&3YC|*2Eea!;;_~=8b)LUBltCJX1tELSw2;$npcHFIw5h0jnZU@T%N@!R)9DS#-'
    '}CDMjxPM)iSheKsJa_dRiTH)j~>vrnkKWAf45?CnNW#{%Aykgo2pvMDjbSqi4z<a_dY4DAu<nDk&Xh~nT4P+NjoEMmgmL&g!D_gG'
    '^ay#)3CG@j$_Sn^<pDr^k^8njh2KbMi_vTe&~0?mfgP{%R^31H`_FA7s|bfGt{2-G6LGtj2jl%oA-hS@&E<400V#@was057k0@<C'
    'dI>o!WPVr46GA4m?dCdAW-O&m{ugRB5w;8l9%UV1lKwz`QnBhgq`_(i-nLY9{Nrq$`<-'
    'gBnB7t37WYXyUgTMxJDyg?}Fkoe|PiApC?}KJ2$_i+BPqfLAZCP03lSF71;t<Aa`u9WqYN4G(w$>>pEo58=R=ki}8$Dr90fy7ygT'
    '<OQNrblzFQt@Ie5YnMSpe$j?Mg=ZN=WvP94erpZ3iRY_c>7r=4L$~KbagVHM}9G|fohU9%j&l{vg#_OkZR6{~x>o8tFvaGseF<sb'
    '@Yp`K3D^{_Ch?SVEyDW#uB~DGb(~ErA0MDcEx@Tlv1g47)6!;l1Iv`UQ_*-'
    'L%I{{_!&dYIlbg;e8Z0+q&$7ID9nt6l7r*M%6ectV4^m$GLks-=M;vw6Ka1xB)>4b<8>uy~D-0-p-'
    'H!JkoNkb|c1JYO=HM+;5;ta#&OH{P=HFbJE1%xdOj|s19kbbEQ6D`9$i~P9LZ{tVc@x6V#z4nM*S5~U4svz*I?1n0+oTjm=P!&{R'
    'V^!G@**7ZS|67Rdzy6>^cKxA5*O)JEk1>|{BGR_;@>3%N#KXX^<>Fw8$d@eVqA@sLoj#I?sXC`_w@qAgsxeN(i4N-'
    'HApU1Lyx}37kZPNk54xp2YL}E|Y0Gk&s=V0&mZ!{qJX;MyDy_EPo(QJE#sb19L)gd~ZVyl+Q;J%WRjn+?6^R~UN{0^W0p=#@jZAv'
    'fVkL~*dDzd(J(3*rKe_qn<~OMzPR|dA;>UvxOis%>Df+UQ+RH=KfC;=<XElivL{XiR`qwPe;3WV~7?=?)6Em75$&7Arx}<4H6?tQ'
    'cv3$J0egNzC_Ff4f+*fm0wn7|S&l$=J48zM90$w41hZR+nE0V~=2L>>+WJ(HvO1a@XCiWN*uxm03OMa0l-'
    'G&?<3i@;}gF3DslGP``6AhLd?wj<QC58QFnD!*Nd7gw;VAb;%6pKVYzW!l4peKuEm)47czE#-Phc^^&UAQ!&AZ#%`-'
    '}G?<vQ)QV)4pGJUg6ubI4*C;&U-'
    'g^zU?>>7gOS1vu0pBZkMYA{yIjV&Ed{$+rEc`z%P)Iq={S|2lJ?TK%$j4d{`;jmFo6doN1{LPiAGeO8;1|Ztd>PWN<ZX^A?q2Bd5'
    '#6sMCb{uA+)J*9Iq?VKok$JOJ|<@Z<XJnYAFspvjx$m;8p-'
    'm%kseB$I(u2o#Ac!cE!tFUk1YvO8&@S=7=51DzSNuvXg8xM_C^30aO<0S_VA?D;)3p;OoO+D^C8z-E?K-'
    'Ee0ChIQ3JfeoBEt0)Y8-'
    '>dBDKAy&VoHfrH@d=6ng_AFvqPZKd+f=wYb(?oI{#KFGLf)*}#;C!AX7nAqV>E#+kp2Psb6IrzqZzG1+vT*-'
    'hCI_W|Cy9PQ`Hp7>0*k{G=50zxB~OQsR`*HX{_`WbMsXK?|$0}NLVbrGGv~Q%4bIJJG+eSv4%N?$DFi;&DpWWlH7x9TMi1Fz`h%&'
    '*YgFQ$0xACUmDBYd@(+WX>8Wy742DwUF<IPK@WYaGcoIiWMkGn!}dk_&?a;THK`(q6-'
    'hG4yCtrwWEv8S5f*gS6a;L@thMZ#o1jFD)Pc#c`vSs%NrgcwY#L@L3`RQ&SVAH(&H>qRjgI35WI2H<;6YfSMONmeIwx_msA(*h89'
    'Kn0Ch%A#&a}uGjEFRjL4qJL0;@@?EMmjpa6wfAQTFERo8Qq?5;)Xi5p@HCCUQkaz8WCjJzcvl+FjW74sEa9q=B}S2Q*e2#%Z~5JB'
    'Qc~$@3jH8K~DCLZgw@!%1pcCQCi9lzC2kPvw9-'
    ';xQ+KH6n{5tEln<^{FvCDkV>Ys4PvraFVDjH~LH49u@s8jaMm*0#Oi$q5*8%WECxEQu%4O)eXAWQ&yQ)yf?=M;`)y#==yqk>?Er8'
    'xPUe}E>*Kl)4@a85BIiGA1*z9w%W(tnWDF0Eyx}4fGr;}39`+fO$mVjco3|jMcjGY2cdd87--'
    'U>a37SMe(;E(Qb!faf(XjlgJ%@oK_NAYql+ecu1Ab6Ji#MSfsV_JJ)~ub?R$0zOm!*8)wM&^@h5Off;zFv-Wn3+`hI7~pFe{jA-s'
    'sEg?ZR!=m&<~>0^`3QnqLLv0$+#%96~>OM>r5yw>rMAy)w9;&n6TOPuVr!<)zp$oS`*-'
    'vSK%OUTdM{PgDUC%}aCAYvM&b@Jkk_Z*>~pc)|#cYhN8ok=kdP3P<E6iqkur0ce0jv;380>KM%)B-'
    'Hca3voT7Y&nt;GVPbLVSf)D=g1Ab{iYl%Q8#+nxgtX8}I{DXms>(46A@+x%D2oF?;BL<`gWYC90o-'
    ')%iIvm)^W04saBd8+Z*fREQ3djvhq6W5;ebhHzjqw?O%X1FY8N=urVJL!}@*)fl^c0y;to>;c9_EpSe&(+xv|o10so#4lE#WcEEo'
    'tkQ5q9j~zDe@>Gm8YQ@VB(P8r2*1+>fuh38tjtR4TT4J{(o9yrqfn}^z!pfTyxfN8KDy&Km*>8Kh#*G65S?5ZZCJ&qGjAT%<Hqx+'
    '(z_?iOX*+EsQoEQ>GDa}BR>4>iJP`4DE{}GAtLMtnM^*Rt=loPizZaIo)twTv;K6obbPR~vk;REZlMe&nfoMRCoh5*$$wI2Kt$nq'
    'U0^xH7{r-mM8)J7-NFjP8Y&VMOTeP0=L?AZ6HqPDSP0oPkC9zY1xYd<EKBB7-|&GQweETT+-G}-'
    'se}2{h<r9R;%%?IXJF*n=v$?gF6rOMu~Dg9F5f1Z<40#GE|&uYzBA;oHC9#f0kjfSU9f^JM%C2~=P-'
    '3aZ}0+$Y(y$XBUUbny&^wLPP^p&{_pqy-XlK;zT+gJvPh0@wF$tU2+$?Um4hu#Q*uFQLci<4R|O8W5%pyHQYy=-'
    '3xs0fiQ<k<7Pp9!kIoL27*iN{#9m#Fk%68zS~MrhB+KI$jYj$dFPNlLw`VQxP1s+=5E{^6Q*^>?maLpO$28Q6s%1?^rukGpZ&X7n'
    'NbscT*(q)G?Td~AOctxWWk&~al3_2Os5*-5_NerTUN3I}($s?6-'
    '$qVWgm4(b&>@nns%4Gz7anFmS_3adHHEEauaFM2>35o7fi6V%-'
    'XM*$*xvJ|*0w#<#uK?U8@5hF#OT(AQfqga3F0MDWZ7)PN8=<(ltqpqwvoh$NVXWA9Kl#7Yw*bAWtBB@CGW<WpvOm@Sk@*?9cIkd8'
    'RQ*_8P{{nBGkpxeVhFG$JZY~$O7UQ-vP61lw<VGHV!>IU2inIPQ~%b>m0PrWo_;F8}=BI9+t9l>I(3o?zV;c%v!)H1wO>bjzkgim'
    'iX)+>}?*bljbMurPZC4>Qmx0?(ZEQF@q2E-_4ct_34m};ms7l-U)LcW4R0^Y+v%L!8syQ_^}|t02-'
    'Xd9we#rRMI<LuqPUhPyFO^7&>K(%;Zj=ig!hJN2lkLX`H%mmELs|>AD`aEU~fN`u-'
    'olG&{0g%+N+d*BxmSwvwn(s@Kj~y7S(Hwu4H9*$io^DuiOtA1j{k^<BR^#DXKTVOZXn2{T!)gF;P-'
    'PC8Eu%)jOOClsoz4o;CORvDdmd`TMaDW+`2_G68!18na4_K1jKs>)S>O%EE*EnJQ%)61P+rA>SkawZ>W(w3~BoWj&Tov6J&7L1;v'
    'e`u6Dwqqh7J|3ut(G3MS*=yM8Ug4BMYSK*^5Hns$HOQIwi$`NrznoZ}XVHfn+1atBjlH9w>$ZvOluSHkxg(vZ-'
    'FVjgzTzKy_MZb2N#y2@V>`zY;iTWwhT}5E8H<GBQhZyUTdh?`4kvLw;<<~S7{qr)p^_i-Tf+_1_Q_zUI-'
    'DbiUz~LK`3f|q?GDBXRr9(8YrgL;<Pn&pVNQqOD6q-8J&$&VRy31#xhXr6w(5_;Rt3i^p-)e)u5x8fB-dxjca5%nuj$M6EAr8fO6'
    '4k4mW#%MzO{H@j!JXojSo)56{e`|juX5@byNnGq<>JGXI{=_R!t^*i=4}YAhm_5NNq6#seNCw_hH|SfOyj}N5+7~BTwIi>}Ti?5%'
    '%%NjCEY(20LT;&STe<9{DG|>gBp}x~i*Z%B8~{*7>XIv$ydhP7*a<QALUWcO>^Tlc$2h)dW6=bSqzxG(qOeJ&rGmwriGD2wm7sXf'
    'jrvwDkNH#kZzJMbjgPI?J?lE5Ae1bv=Jsxt#xY^VI}<{m>YQPMnON9K)73q|S2oteRD4IdQYRjzK&kis5I&YdD}L8Hj{yd|75TYD'
    '*5f4{7-'
    'cu?4=Mm1pC;hj4Wd8=Z+NFLIN0a#5I5I7QG{L10x)6y&0~N<JSzzJE!!{SJa?ln;ugHIrfD=rlf0Wm}?IPl!G1IX3aY*7PVkChuB'
    'Mkm;I5AO&$OG8vT(qhg&(;(nvITDiPvcUt{6y6j1vV*2nA2EOp=D_1Ale|MC1Gr3f!QPxe-'
    '!lGSw_=d9vKErY175Q22;SJw*=@7XnKx43ltQ#19sON>z0`B-r^7A`jOTPK4oLV7M<DzXlHWV9-'
    '#5;U4h{Mi88fY9Z0NZM=QIW(M^Fz*f6LV!7fLI=m!JZLtj!YzrNO@U4@eW$PmA}wwBRW%Q1GUB}W^M!D(gcB*v?bwNSLg0|>+Hg~'
    'I=eV%)s9+1ZO!1%u1_v%ZjIf&Fk5FwhO~Ej;_jy4TZXuEu`cXY#eQw=xV!u2v%K>W%lk99=d0TFvs<ye@7Zea+|@egr&6Hv=batz'
    '3AfV+_V$zZ`G$6ZHaEJudlE(r__gcW#jylT>gJYnd47`KZ)~3Q4PNV>Jv_Vn)!vc8?;bT+>sfiVjgESq3oh8{959FIX#0HgDcjt-'
    '++kJZJb50rPFa1wx#cuEb5Kt)J#z7rUPRAqxg~0!mSPO%_|%uUJpHpyTi=H}7OOyR*=_11R+7~pnfPqlex`Qi48=U~^m0q){Ua?P'
    'SxhvKUT^}7v$S7u*g~@+jKreTa??RYSK95)b3DB69C>eQ__r@nZ{%`jTE?7OVU?j}oHzoyKSTVItEHs^$rAgg2vawZ-TN#>B?+cl'
    'yqH0i21L;_?9f{$Wk9^I)5JzeWf_eft6CGs=#%JBQ`v_@MRJ-b3%r^Q4lqn&`(l|<OkQC`%@P?^Wf7xknxV+p;uKlP$)-'
    'W2i9P{VzuAaLwag~+5Oi(;OP7_)iV8haUO@1=ph;^D20VlV<`vZ?$W`DF;E$V`IlQ|t*U7d{CQULM;gapm&8YP3LF;_wr{wm{(qR'
    '*s{v{MD9W`<33_A|_bV!zV%BxY@PJ4xc-RcZY-+ss}ns3Dv&EV1u9z=nP2^t(bod9i&h%soBE^M^Wh%_N54OlXXx^lEOH-Cyc=G@'
    'e&PP`U#IybNc+`xk=7mnnVd^7EMjskq0&nJq+bn@t6txVR4(K}rnw^Hb+fFYc<o{q?v$&ejS)#Y~DgUHyKe$ly1xI;mp0mfx|)eT'
    'hJIFOhjYY2SiSP43SP~o_WC|5+J>Z*Vh0db;0yeA1GQBgHn<FR3Ak{(NR$*TBvlm343NRyxzM<G2CIAeu8z?zL31dYCgh50K=HT{'
    'yV)1Zm@auKht6LiB4R7_P!2O?jGTh5<*;+(G?i?yROv9{*eyFBsjt{cMc=`()!be%i9J`>N}<Lk4db+*=@?$6b(*T>3noKW9f@9i'
    'Fnm)q554V_9HUJDz~PNkONYVGqX@zt)w#?jICRc&o!XSZcEo)O<j-+b0PS??Uw4#|1Je>tjkYile0r-'
    '!Sn#@1?hequUjtxnsl4t+1;FLt(1*16hFbu~n%9cO!;wBb9wr-v(zXMB_RF`Tn=z1}DO-'
    '{sE5899!e^JwLId!6f@k^4M9Ts=BFJ#QLrtG9bp6Lv0YJor7w?uiTE6>S}`##T+<>1+M-'
    ')2k+~a;`p8sp}bE`}d&Kb#ZoGTWbl#mwSGs)%SNhT-Cnv+5V}p(_U|c+fQ~|JCeTcTCJleb-'
    '(jMJnvtvJZRjSg3)I49#Ozst|{wiqed2waa|d35rOUp88ZvvDL;KH$=Vxn0ujr8SZ5&6%*<nsUq*v0!f8`d=$o$q%KiE~rJG+w3P'
    '6$0>zD)&IAF|BIDxA)eRnR5`#xj1K!9q@h7ycgJ-|8%6?CPlkD%ZsTD-nh+C*L>>>zO1$p>a5v5aOV_!o5C?@~oqVg*IkviWcXS='
    'L2eMvTPsJR=&G&LAXUhSwB9VL4uqBx|WmP2|7)KF*CLvn5G2T}`<Sl~_pQ*JaZW{01b}<`Q+?=~Lw-'
    'l~?%8r;2n;R%=UTuz|@_6(oVt4Wu%HDw~qZafYZYqfPu%O1TIm@Si|r{ma*X0~0{%d1@(8`C`vAQQch_gbflfQ~)HA%q_hms_#zE'
    'B*Rdr3EheK%B>wR;;Kv#&ZL(LsGrJ9H&X?8gx|)fbl9P)<fV70wE6cSxAE@SB4WgiZN!98Yl<M`MYght&hVY~WLabtUdWywRD)Gj'
    'pvp1@ixF8~Wpv%Z46&pIiB~XErDb~Zuc)&7jCp}ypg6({>ZAwPBRKDaU})y`Gd{DQO$pmZJW`Rf8bcJwyYpLiC3KPFR4A_-LvGnK'
    'saaL0o0nURPyNeCA$UBR+v|tT7K(1=(!ZqFETD#nWg`i=6*s~Zq|FqUWy@iAqyUGaR`cg~-!Xx^VG#QuFL&^Qmv-o*U3-'
    'qXWsh!ibe(x1!-b19XrPyPs8@_m1~oZD*K1&gVt|(OELX_6073&M%MLwTf?{nHhE>K@TY4@?|1=k=?t4gCinZ;->Rt-zZ$h|v0_9'
    'J)K3w71U`kb4RZz2y1A{dM*;I8Xu~!&T!aAesti<rLq-%mCnua32m9wzx3#dOMGwJ8)X%#{V(&W6#jTN0?!w<|Ub8Bu$Syu-'
    ';pai_E?@pgL$D~|xAYzFvF<z)XhK_cJZ3-'
    '*2jmdIfe^6RLeKKOmCHK(cc=d7b5l7ZznIp@tqAE&W{ZfXqy&a7ltqjFd<k^m`2l@B`cF~m`p<}k54KL)8ji%kO$(M_idC50~vaj'
    'd{Ko}zkqZj^{@jZEA@8MEHyvj}`%0R>nVtErWqK-'
    'r|Y*~xZFye?!Z(v2Uh*dA?h1QGCObbCUKugxuXHsPh%10Ms%AiC~o)Prh9c(fk-'
    'DAs*xX@=b<3E1!i0pZ9W!Ka;jicxMi^dVw!wtXH;Fa~OErInJ+&EsZt^_Mb>~YYs*24YgYP-i-PjzzL3-'
    '|fqi<Og|&<(U_?B&K~&v?5VzGy$Ht{g8x43{Jf1HLmdhJj~1?9WW4(^l=UKQFEjW>pLr%U28BI-(^`Mzk{1dw$Sq`lf%y0L-'
    'C75nQ<dz<creK&^tDZ@5}aTqaHf@oGzdDDec;L36Ydpv42+9MxTcYLHST4JpV9a{>JxRDt9dkW8*ZKfU>wZ1@N!i*JcpV%aW`veW'
    'm-3-henyCm(d*^Yxf&+fV-dI7qLY?<Wk9_%Tgj&o+9>gSQVMJ#CX^=!H)2ufXhKCZX0yU<iSiUI&m$G*mO(rd5C&oE!fu@xRw6kZ'
    'lB+2Twjh!!u%lEDj_WEvum^d$kIkQc3@z#-'
    'kWNggH>xeKF5Z;%mAwmUxAI`Q~NyNXb$XyR7W@0FfHS45=^H*J}gTXg%d2zfr4&EPh}0H-'
    '4HPQ=ShI<T5&W+V*{)}I1Rl~CGR6H2@IvUKJLt#6f%4_8L!6*juC#=t-'
    'er82Ry{I*YQp7%Ia6dyj^BXFD|X5(IvB&wE#5u+Q#z7dhGGCGSD1}Ubhu@WXd&{(Pj84?!Xf!~ov@`#Y|Pjtk6MmaIkAt1HPCtQ_'
    'QJ38@XAQPf_Q6Q6UY_)+#@?k>5tjdXXP8L*F6qP9fHEfz9QWQqBOo<VR56B<`A%;af%OOMJOl;-'
    'lTZ@uGU*G(ZK6$8^q|g6*H?Lm*HT43elotrhH5yb<0+%v38fkUXurAGil!4zzPBE+>2XLx^0yy$o#F)b!9O&JkF%t3M`Ep$R6owI'
    '%7fp(D^XS^|>Xl1%R$)0&lh|yBUz2qM@mORGRZ<y|R|Q5FG@TJR*)(NC(iF6e!~ZWZn8;8e{@r^~K^h1#k#R)E)CVaP0Y8higBPX'
    '84}w7%*hkYd0`rT-QIA-6L0Il1&%{@hMx=o|Q5cOO?q<M13KSw=6+t9tuW%gktTjd8;aX~0ka$(BxMXG|OE3BLn3E-'
    'qm5FyJ$&&Oo5LZ32kP|Ma2{Dk+*{GEic0^|YMwh~7Q5i^soy^0{VI0r%bxz?}k=#$VE6kCnrt!SUAW^eGe^X*qNs}0pHw9f*I1LG'
    'MP6}l*e^CT0>D4dErb**0DM+M=%SdbRY@IxZphK*+Nuu9dr<~TSM|%gQ(tj+K_5;5$kg`qU&Y@f#)Fy<oNao*|_Gi?V;bit+0TwF'
    '`RJ9Nzl-y^PSb&|NzqnWeTOpmoh>ptZwA`aY#6;nF03AB2GOv(N-3h78v>J*|+f&k+hX_&;`;Ak{AFRM-'
    'E92_2p(%<fFbWn8MwF1iXok!&hGG!gLKJmF)|X1xeLWbLDgWqY<QtWU^^gQ9qb|+rpuk2k_=L=@mED8-'
    'Q#<f`^_)TpNn7U^<QBdk$s~OUeCw}&2vY^+i1;AEydDHhhG<m~ET~u2wBsU?;HpA8#1;AZmQm-'
    'v)u>k~M|bpl=(ky7g_SDEFtMcboS|6~ry_-wHB-'
    'T4*3>w>Wc@3pFQ*6~sDyn<VL$%{4<XWpACaWe8)nFF$8Y27i7!6bG55>g2lYe72;{y!-'
    '6qH$fqCx&<{onSjV{&Sm=mtysoqC!l){)WQVY%E&k0*-'
    'o<iBBAB0W2ozP#Q2{^J?FIz%|Jil}ropt2fmXlX{Ph>?Y!=t_Jwc0irKqbqa$d=F@RvI}SZ+oyAnB{pEWVo^g#uQbSRmEUf&D0rD'
    'P>FvhNr;go772)#bn-Tr%YY74tU$Fpl?V-'
    '@9iS0DImeCm6%ej@x_x+<VmDSMD#kgfa<HWcvLeoB9Y!wrZ!wK=&XV>xmKZbN_@0USi9S2JieO+>)im?gbdd(?k{;O&i&7@8#^;-'
    '<!8&M@dzv}0$;Op2j$hI#uIx^lh~P2DDY7K6nySj2AgWxh5|2~LhZCg*$;5h!dN^IWJcxph%H;seaan+VX`<5V7i7Ks?aj|_KK?('
    'y{>k_L&#!;_ig;J0+P;v)cMKl{S-'
    'KZtWJrN1V(>{ZI?Erw{vH&|gAp?ayV2=_Fj7&^DHS*RNkrFAov%Rz=~anig;Y?k=OEK^6U_W*J~F1~J07BeWWW{;IzR>c-'
    'pNW$IPqJJUgLaUTkjnxPkDK5udyoe=R4Y7u(95_!fQ*KPE&<o!f}UjP--zL#W+xgDZ*bYQA!Qy^`(6WU8B+@a{C&UeGgasMq`nX_'
    'XuBDj)Y?dM!+{r_8YoEe@pbYOn)o%H~$Tj`-'
    'a9Pwutn%Nq^(`D4vC8Doa1IiDqilj6&Ltz<8u+Dyt~!5<<7cpa0_K_cwnaCj5`d@6RVZ{wYFVnj%Tc9JOBGZ=sMF4`oXa^@uNNxU'
    'FIY=+YriD`KC0O#i9d<|Bv(i4w;vB1D3eCBD&5z$AzGMRLV_(G6fVrje=$4d$Yz>vzq1tBD-jsUxRJmTVOC>z9aFS-Fxcu~QG#Ub'
    'R>YF;inJ%e{|%`?<RFcO(sU9O$F!L)<p~c1FBR5Xdg33r!y|=C47_Ullk>VWsQ<uw@a$&*CIT)MSAXb)IKb%*%|zTPk9COF^oz6v'
    '!R|j9JhT$fNx6=GE)(GBl|6T^d;Xl&&kkqm#Ijn8ee(&T&E|3KNrQZdhd&0m<to?$~wy{-'
    '3h|@yI&Ma~jV|Q*tYuV2Bv27DHTbju9n^JZFQ|7>&~eVvP$D*}s(AohY}V+L@`Eo2W47)|EGTbLIzI)%`!4(5KE2xel5}yNFczbf'
    'nV9H1qHUwOalv4!b}%2oUk#$Qp(NRxO+4MH#4r$+Sixr0)rw!Y)Fgb4U4yC(Qn2EoyQGylDH&v2B<^*Ud||@gaS_UoAwoVS4%;*_'
    '$^4z`L?rT`z6!?W~n}GT(%0EH5Cjz)9sM!*q##w+mQ}d^gj-BqovD_VZHxukD@g9<A5*_evG|_v-q}(e#-0@Upqa-'
    'H)j${=1Y6bT6ju(jC-@ln`hJp*+`E^n-'
    'R2C&cUvlIZ>D_4_dL!L<HIS_S`#p$X?C(N`GLe|p#<4!Q67oxmS)2>{frE>k6k0yQrF=l?|}Cx91_x%z*8IpjWxf=gv$;I#PBqSp'
    'a3-lDvzp$z;#4E?9i7$9I_0CPlEj_=WhSSUaeUS|0>d+6`)?MDNj)3mXHPv%$}o0=T<!#xG8T@;IV3n6eTC-uR$7Xmpu<%NdI(bA'
    'SbL)+U<v~DiIfN)1R2A(5ktOQz#yqsxXnX+j@9)mGih1jyPA~LFIVn!1Yuks=<SZY2}9EB!yXfESFQM*b`MH_q%*+Cg(dOKk&5q6'
    '*_RqFAMTm$&$u<TMDoUdR1Fe2|Pk%{fAaadY_LeK9L2Q7IYsjc<7-'
    'bkv@`s%2+_C(jcxXLT^4I4Sj#yV2c<)t0mz@8Z{pk#32ETZ#$w;+5@6IDSJd3Fkv26M7NIv#KGm=O_YGDzbDM&^*FsU{XwU3sgRd'
    '3z50UQ9u#mYupqj(-@JRj%_qD+?^EW<xv#fi+Y?L5#+8APY+C!pS3-'
    'dGeoTD4cAl1wH7G$&>v8L|n;JRZ;_f*{8}8OYxpeE`Gkr6_xgto$ggP=oiS*v_nrgsP!8(+#xPj6kH^0FUIZCp##6kQeUc(_Zvl9'
    'le%@}(UQkS79%lUjSL(LMdnryyMZ+U^cr`zLegkl1|d&nr5{-'
    'MBKQ26uxlB>JA6rP$(OI+U(}#glzPl&|A2U3jTaOxJ2EAUNL3Y9VpPnkjHqc6qnn}$NG>c$nju<9$OV0i;w59aUisD(1r!!%EwC^'
    'drsr{GSX9Gyx8vC@#)ocVqlo!Gjvx&FWnwhPk_xBM6-'
    's;26((}mfsMRW;=1RPU3pEEDRqVb>P<Qm3zi!eQe?U12Z0|<Fp8yt8%^41Hl*|JqCJ}k##PoWCYie%wAC%{@oq3N;I8xsRO7Q*`o'
    'UA_=T_R8t`RU>?S8&Sz>F|i69p!X?c|M>{g%!wpOgQ-'
    'fQaluF|*;tbCcAL#v9XV;xdIE4|&2X<e5V8>+_?7m0h~@A}2XS7d>Qu-n0jr=mkOWSJt-oO4Y5s>fX-'
    'E(K?y06X`2@ok{P3WjWFn=OA)iC_6Hs>}bSu5mpSLqFWWk;;;%nh-'
    'h)LB<m2#XL&4R72_O5P9<99^j_)k664O$svO<NM6}!pq2&YW)<%}OAcAmhHo!<HtGZ#RJj3&xM!ayAXLLnEWCgca9qT4CMVu>J87'
    '<jA2erT`%|Y#QE>j_zX(6ZEpo=TjJ0^Z_w51rOc?jEZQ<SkqA*V9-'
    'FKHO=yMP`2Ih{eij8uBR9BK3rCr>38<;$`bYxEdBrvMWbU<4k%Tox-b3(F8qdi>C5stjQZd<<K7-'
    '08RRBk198A8)Tcs%{8;bwiaEK_yeXxT02hMXgG5Rj5{Zm0!;(|M2zApGYtI5~3*({e+UQS71lSs@kujvagq59+JLBl`2VpV^jTYX'
    'i&iw2C7s^n<fzl8tk4E5e32ruK-mBU|pF4O^B|s2zDdvH_9%G*#aYzBENMSo%GK#uS5ab3*1@g_`L|L5cgyw3{zmI<%BjqBBSmV@'
    'vJ_eVev1Z1AG}F%u6>vgC!iC2hwZ4q6_+W=}h#4LGQ^*D**T~b-'
    '(Y4ydvFWa<O`_3wH1%!EHLyJ1@GMx}iwK=Ai_0G7y`7&&Cw8R1SwzTS%_ZAr@Wy^unSNO247~VSsO-Fa9Sf3j68c!RS7z+Ed%<gx'
    '!|yqvn-~uUap{i-'
    'whp;eMk=mnFBIPGXP^llcp>v4GUYPPc<+r7lt)j976<^ZWK)VvUA@pkSsN>0s5?lv#B3;eF_97Z;9_<#Hr4*6F&s6U2O4P?1<iio'
    '}Z?5)_Gza++=L;`aBxceFPq^^;y=6jjpRgos%xOqP^Dq&CVQ6LHje3E&0eWs85UOaC%12L=3m3-'
    'u90)&~cBEwns!Ucv;UQ`4^~$m&Z9gL##jpt4Byf-WRB=cjBv6gF{UX)0`T{ngEnZvN@!r>R)dZ-}k-X@a+jT$;-'
    'W$whm@w*HWSJD&6sVyjA$G6e{x$Qm{+MJ7&>!ZD(#N(>S)l-'
    'pY}uj>jzDqm3cB9SqqI)Lw&R5cZd%jQ^%5*Dq%%mO@2OxmK^ZRNI6lDGdqXqpwQst<t{Ann)<t_J@u^qR?NjENk5-'
    'L8a2fU#F0emtj$yda5n&j;(mu3z`apl{V(KWz0-J@AR4-'
    'bYJLIlsF3n!Esb>cj>51FcSk53lAx<`q%R7xbixc3($ux5!nFL{hafJ7tol5V#<iV_miNu-'
    'v(%*<hd6=YwoPJ%(y<imIv#FH5Y%sj49HqzBbcca-Lia$Of$_KN)EsY)3{vTI$>^dW_W+y$fAVLO+rPv6;R8O7bV)6o>6d}R?{l|'
    '|MK$8KS3NdVstIkrTN#AJc`B9aaOwT&4WVx%qHN4;}hXWwja&k8Y=PHY{AW0ndS#)$0e!M+LWc(~`mVr_$BK0zQ>pUBY~hVgYo6$'
    'Mu11%p96(ist15~C`bLL75WA_kr;2nv2<iuvw0t0>BxD9PC@LK3g?rXpbmW1TFziXbwYsOt=8AO&kce~NQ5oc?XZZW@<*{~(=VRM'
    'j!qP!@S~!w*dIc#C5>jYF2Rlyx*#kn#mBpLVaw3k_3(V0>AT$`Gs6;tYP=h_rdrT!S&Qc`OjPa8g~!auV{WPpx-KRp1#yb2X@N$C'
    '#@@b(fg|vSP?Gn~m9F1v1i*ERqxIJh6Itol#lCWMqxQrXujbEBjW?g!3m*2a(PWXlkmQBr`eS62GgJnH-'
    'p9P2$XM3EU&SPL%Cpu2Im{@rBp7nZRFG;_^o~pMjx~v_Sq2<`VJ+Kc!`9e<begzfmY}QvWjOk+IikyCe4~DZD#kSmI=MS$(E6_gL'
    '6HddBT-KI`wE*81mb4e5Ms`|AAY8N2J&uJ$%h?7g)XSF4Wnnf8vJb!$h@E_W{0*;-ZP-'
    'h92?T0hd;ZCvkG#jD+m+O70<jcdQR!?WG9=jW_0JZYY9I=xw%yS1aU%V~PM3B9I)hEr0D=@M;f-'
    'E+`)Y8^PH>s*{u%`28ZkHhQpt?hNtgu0@7OV7L~JyY0q3>(_)`UYqM!?Dh;WC#b2PLJK_o|ET*PHAUw@D}MD7wbapx^=mG{p@=8f'
    '^>){Pp&pjdgmQwdw*+tXZ_^4wZ6aYi%**SPs3e)_vz`y`SI@AvxAfU?E<vAzm6zIm`FJ{uVU_u{6BWE0raCev;Y50<1VivywO6r|'
    'M<eWGylh)iGv0eWEcyuXCXDZqt^N5=_jYG(c%e}4Rl$EUzvwH<t`e{nGZ*=4aAee6rmBM8oI0-'
    '62lt`OBOHAWHeJ08IIEp(UeWgkkkTs5$B+L<qY|eF#{5el#sY-+0@#%z0v2-can^ZT$v|UBQdheA|G9jG+@#e-K}j$+w-'
    'rHQ$9MGqs-fi8g_c~aIK`T4D3fp3Q|4ICH-cg!cK#2Q>TXyfT*uOkYMKR<hrM*el2$sYvdh~yXcg74Q`}H(HJ5~rUot21slXp9(o'
    '%xPaFZh%=2=Yi`0P!VUcl|@@?<s#39>y#9{JV)A=8ImRl6Gak6Y#*2<z%BD4O_Z+<eC)s~n}k1j2d**Gg)dFKejnDKk?3HR*Yq?&'
    'k=*(t&t&QCT?Sw&sjq$P%Vm(gE>a4qE!{R)^D7g|UM*IuCdbP;FM?FKExEE{@*yc6jtkabD`*62CQ$Q=byYOrOVZ+wR`j;T-'
    'ujdZ@E4lv*vhIK}&ROSU3#4wm+=uuSpoo9e0)tAUc`t5Sq^t&BuF~HXib=#|Sx*oQ@p-'
    '5TV2_FL;27rUKTxujk>02@}lK$hOa4ar5PEwmzx#gu?ar@n_Jr<xu`~-'
    'OwD^$F$Jz*s+9Sz#_J5Ae2YT(U~p=prD1O2<%z0<VA)`0Ss!rEKUE;pYkf#(RDD`%It?~`MmFPU>cpn}9SMiWJ7U^@O}aQ6ls!6='
    'qsq6koJu>gGANSF+CaK#-hB#ReD0@gKA&@6SyXw$#Koq~P$DWyt$hg1LJ-'
    '4V5pR35OhQ)V494XgQBeCS+q>**%<N)z>}EDXa)K&e3+&0bdS0d27tG!S4yVlevzw`vl*;zw;K(CqhHekjT0hNh^cY6h=LoW?RTr'
    'xPbdV`WBTk<OTwBy!|1*5LSpB5X4q6k_9vllaJTMy&_L-'
    'H3}a2iev2G=|uYK$uM)Vzd^(HlDA9l^$2IEv~ZWoftynyk{P~=x)`XU!3-|vt!q-AG_`C-'
    'o7PYx?<p+8Lek0?$b^7x%7PHf|F`HTixpAdDRVC!rBvW)jkgCg9W{dM?A}3k)O9;bdh6s`j0gEZPH=ekJxXq-y+-'
    'L=WWzOkGPzCYBwK|kAQjj@aCf_Ia<<>0uPz~IF<1f`T2OA%2u9_qt~%{V=AU98k&eqmN$4y)<sd#WJN(HVB4{<+%Su7fJ^~8S<y?'
    'Uw&U2y4U?fs(jXC<%!*11>b=ekkQsT0{OUR=cy~S@RT`f-'
    'M#ZvxdM3fmJ!MrM=K=tVZn`YzH*nhlcI{=kVfLeg$9#8U!?fdYT(o~~cH%B|e1OF_EWKSiuq|uU8{?}n)XB+WD55*=lA>swoGI`l'
    '+#V%?W<uMwW<N8}w?iB~=1#Ng>K?L}EY9DBGez;$^|e~M+f$0t5QWU}=3q;GuIBt5@<C{<DoM%|82}wwSSSB6KswHdl58-'
    'VEQt(fu%c?}hN5sqN|~goA*56l=`?DHI7pX&=r-'
    '+ke`(M3w`A@4`<q`U4aFuoS<+10>bLPcr}Y1)Ra<~oZMoMQw$OE+*u!tYPrCWTc=RDUZR$lI(oKadW*gW=4lbSeptEkrwB@DgVuB'
    'WJUoda^P{vTmC1ZG33f)H2f#}*ytoNYJGT}GfCb#J4rhEG_u=z(dFAGK9;>#`&c#AG;yTtAaqZKSc4!<Nb{B~{sc<1o{rS4su9Jk'
    'JM(eM5hjH|4Ys{|73f}2t*RZmaPOlzjQN8LR=(xg(X1z@3x;RQ56vYY+kl;gxncG-'
    '!1OC?)zY)d{l*}KlEy=B>o<%{eO`w#T|qw~HCAPMl&<PaFOV|lupz#;)Itjl|O-'
    'sjoNkM#Tn)H{e#k!*OJvw4=tg~Msl^AYc|flw8`9kz)<<D##5SO(e~ObbzQ(`)Ev16`25^fh-l7(~5h41e-'
    'V4Hk*Z?KQ<!N$v66lO^>jYa`rI9B&4xM)NKG9!jMd^{>j!81*q<x#8o%C4#$SRM$}Fv!9gKsQii2g3GEGCsZrHROLQcfr>uw6zZ8'
    'Ec~Np9I~`f~W%|tT+}Dn}NxMoV+joP}v)<0ri}Ag)2M5p0<|yc&pLwV4NAh5AZ13#6yL)o+TC(kWbU*4u2^hz5C+vxuQzW^GT`im'
    'GlkW#Z0W*pv@lAVamOG8StXi7&Niw`53V|n`K`ho(5j2L_NGquVGa)y=(;3QSwd0u47`v)f6`Sr+xLmnx-'
    'ffI9Z71bmy@uJVG2boSfIqm+OwO(4N)^JeOxxlb_dQ+XQZUWshOaq+;~Ifu7`nNI*5k<lYfEdCtYIN`iW-FLXkhwoJ)va%@~FaAR'
    'w0rFTT{^ROv))S8>93$SiKD*TtXV7-k`bH+PP1OJ&R0n!Y&yh`N&ifp7-'
    '7YBUvYu8oDDr>Pm2XJZdnLGAeXw`TlFFv|4oBVRsvqOw~0g=`-_OVMY8-'
    '4eWBqN<nwO#y*|uERE`J*v<Ep*=P@A5jNN5KyjJ(;G0Qb!oJZ9qDC_b8#;>3+MK}RQ(DE~Bcw@EwY#v;tAx2KGzjB?Xoqt_3^oTq'
    'NU~NpK519<;J<W|RTrhYll#;;vt#~(2|{@)$a;G4rqQ;NP|HaSaJpeh(&sgN^}84Uc>N3Ht@_FmDvpJ+Rhjg{s52hAqp*UI%&n@A'
    '^y6q0`J(Q%)|3oq4ZYTllV&u-KvcjSutH+vCUC{u!~##9n#`e$SbtIlgmCbGVy18+-1v`^Z?VD#NXrPL-uWhGdycPoVy)|L!x9bV'
    'n}#r432U|I`Ic=-'
    '7qQM<+I&mb2JF$#R0vTCf1@>;LVtgnvKr?V<y@I0T^SF0<FFrf76Y4e=c`c5RxAU%ooMJI0I6{rhn)_N<ePAZ9yTwDMA{v@GNtZX'
    'mA!-'
    'OOxskLIlrltoLMCaVE#kZmwkeem)i9|r6kedhkOPP8Wja!fAP045<d9)+%_Pt+;LlEO6UV2yP6y+7*;4XFByy5sfa~m&oG&8Tgzj'
    '$k}%V!($$zLOpSAoYL4q$nlBw)qQX3PW!cPSwi9Wyo#-'
    'oT*sra%b+TQr8Tb4p0Lw2olYIkoMk|J;Oa;}}Cl6ndU@zfKFhOk&d#1fYfW&iz<D;qX3XOY?t-'
    '%UufW2>lL2JXfamDru)LHcQW90c!Y*DoEU~TYsIj@5k;$%xj-'
    '1;xVR}S5~oUfd&<SVE8EwYDMgf=PBEy^5&tzZwcxMVO0EJK3RM?6;((($#xbS)k@7Hp?pxpm-Yh{jLL^NK3Xwo?FAPwR@)KvN#Ik'
    'RB?vw!?C+uo8bnkljzw1jZ~wN+E+4#lKPmRWC$h*7%?!7+vRJP39DjN``3i-'
    'S&gbWLI=pzgPG9SuPP`&7s3#@dQh`PA9CrBQV>=ItIQlAzG5aI(0Q44NKFSjmN_nmQF<5jd+8b4MrL|{=taOU8-'
    '5q@L&lsV9W%tdVtFua8EeImJXQEO>l_fl+6)Ua`j7CRxY+A*~s9tFc**1woou|P(@p}!O$^NxxTb<&?OGNafcYd0+Mu<%TdyF|5!'
    'QbUnnzC;mnF7Yi2TlwGK<gg>)xFDy#2RndIztpl?e>!cLw%-'
    'aF1>%!mQFT!0A7dDk+&S_9I9kB=mHs}g=G(vqd&a@x?XX}DZ;6Ad1~CF0Mwv%K^2?=S~cz(~FP%`_OS;-oT8Bh({g-JKc=qyk!p-'
    '=$d?1mhN5)qdCs&*O0Bi(!Gn2B`*Es-t#=Dl7T$io$1pGi67Zx+e-'
    'I_QhN^Z7&)OT4Dfu6Yh^a*+~JL#%6%c&GAnDxF@=ym*DV8khK(PEAXF5j4jzIGME#B(_efWzC1i4^w6f-'
    '3@U~2`a#%kiLg_<lWH%Fzh1yW-B6-'
    'Axli1#6(lOX*Ge3ilW}j*>aQk)qm5+J;`TJ_7<a4{G^2zt&V*xWhHLs7x9va^9`!WIgl}+Za3Z(C<$b7<{)p&Md)$lf&Z@!xs20^'
    'v)z-Wwc1#O$^X>jp?XxVq+jrCDqTOGTUwdimP<94lUCzPBMx`?j`(W(KNfxIUdN-'
    'x8Lu@N&O{*Bdcj6(!2{uH@xvKR9zAidzqt9T0#F3nV!5i+mrHQ^K;yAk4G8j5r6bp1RTJ5OgXKyrlZAR~E)X|h;R^8BN+6N|I@0_'
    'G@x#?b5%9yyDsh(#J24=EVGHx-RG&!@8gRvP8ZIZOZ=U{?AA8F(5IvxF`c}7}v0e*A+=`voE80jNd@S5Pcms5Cq6`1wij)=kH9K2'
    'CGawCZufh37$k{Qcr(7o&}m8xc-cwOza+KDPJ-rGIMGWE$#u|DZ_<E+&h>7lTDK1>M<pT6@bcmPv*JNl@|YYR8*bjC9*@9JE0JZ='
    '4_$vyjh#pU*`Y#_tAPg5#d*nIvjmpxg+HcQwtw%M0XKHa>pENm%XYAzYv6t0_Oxh|6-'
    'bY{BT(0s0>!Gx|kf$3_7<+y%8O(!s{3d0IWR``8Yrp@M=N3w9j!V&}SY2RIwJI(>FdZW}zW_qR!eG&TSI10aZmwe6UU%RV+?arS1'
    'o2Gv^)vvpg6Yw)Vp{qvsn(7ys9D<)t`tGeWFgRw5ytv4)^CP6%t|6=6i@(ne*~PEMsW}<4Z(qJeEJ`hlS+-%3YV6<CZnzso-L-'
    '{p%4+bT<tD2_=!S8=;9N_(qSL7)U#*J9zWL(2OM7i{;WtqrukqmBTM6`1+9Z~4Gs^Vkm=4qRYzyYAX1W2@xNqV-wBd*6TfTG+kMo'
    'iRN@;BWi%eAWcf}AN80PjuNIx^bMcfl3(V3~`We2|0t^V$Fq))3Ih#r2BT<x57CoL-'
    '5(of~3NEVm)V%6RN8&v^TDi#dJQ8bbnKKONTgTB6UHtLOY)p(5&f0Oz#62ib5Tw2!UN0R_3uKJq^Ax|z{n%X5d;wRjg#eq(W6mxN'
    'SUeChU;fyRyF=Td=cBvXug%8MqegY*cFsa-IKk7}JnC2#2_evE@`cYrRZP**tGK2N|9WlrrUedtxP5g7q`E}Kbdc~@iFmpo?WrU0'
    '8Mw;K~WU1bZ0(Tg9Mfs5J57PiGW&ysB%l!54Uwmf`4+?V}o8DeJms^b4E7p14w9SAzToZv5U~gea-WQ%GDQ7YuU~Uof6-H-'
    'PXLW6-umju}nu!rgGrA!<vosn>U#9w!63cR3-'
    '?WHiOc>HMr0aSvG2w3^X`omfF5Y6g{#r}@>_^F4p6m@|{Mz6xVwi>r+pSKvMQ7!y(0?#P`KaU*eu)AD0?RSO&X`;BHJhgOUp_YRD'
    'kTV%-0i(#0yb{Z=v+q8^Bfv)y31XS<dv@$p=M8B4pJ1Emw5&$5g{(FlzTd-'
    'x>qI)@$78x+1;Jm>jz4u@9T(@HS>iQ>8+$|suo|3QmQYQ7t_j%tV#B(xwarQ<q)byJZwjOR$=|mCS<*MnN-'
    'R(JyuOIRMcq~m{*t5GC`xV5G4h}{WPujn#<r${IJ(^*uLM+TE9_qbhSEuy$FPat)T~20|pXO%Xn0oLgZXv?nf!UI2W3WhlwADBUx'
    'OTF~8M>dAu$bnsn0DyE{^Q+43|YYk*-p5!__-l2MIpU1p~gSYLcFF$}LiOWPluEj19c`${@^^~Q2>>k3dWpTO?;S8yv1D-'
    '@*?+o<C|)2W-'
    '8aorkrqxe<{IS%DTZRh+3KvPd%z|Q$4$!9$kofm%<_3{iVYc#aBBvC`Th4~>elSt#4fV9a|akPmx+Ri<?%XaQK+@i!L)VgOl_e^R'
    'jpv^s#+%0oskE072=khzr>bPkio620vYM82%0eFTe9=#&5<LDM!r`B`ZP_4T=hr4^Lz*@>5Tmje0o!cm%l5V)EhRY=Olm?(Id&}i'
    ')H<hZ(@9vp;U7=z)YgUd!XdY^$$j9;(^^R3QXC?S%PcB1RL~h)4ta1YDKTJdJh_!g}Ers?_(ah95{$uKU%%-'
    'axr8s!78B7>Na66;h2)_|@%NPak3<cAdl9&?0J&#)&b<r(T=(>PP&9%5^*p6rGoPD+AvqRj`2Pq2To2nN-$K-'
    '?piRB+)4?U|+uU%9}tdB%*EZkRQUMMBXn&YTla8Usxr%tI9DeFNuH3O#-m1ZVUS<(F+A3Z!-'
    'unVHL8U!g41Pz_r;n#rYMbXK3sN<OCa;zq!fz6q%F$dYE0^f(x6quT0O3Si64^t~!tUAbjGA>ZQeS|LRi*LbCWvPN~gV0F3urMLN'
    '6wEsrPsmB$G_V8HPiqp=)XA4>*G$S=*Ap*i8|NkxhnpnLk$f-8{I4V$Z3%F^{t?U-'
    'Wx{H?CvkFgwlnQ=Ihs*9d;Pi`zDXR@s7&U@YlWRF^*)Un`X${KqqU2lGb2?r7D*Lp<M;vBiMhcB+Z~I6NcpOA9=3`{8m5hMcchFN'
    'e1IRXs!KY4?Ljz5=4v~9Rf3R?aGbaEI&Cj|)ggG`y-2R6=OruXdH?hbt=*kRXZwe>2Rp~d`zHk}t0m$%TvYf;4{u~!-'
    'AdxM**=M%?DJr|E<rcy>7?>%MTV7F#SAMkbZRo2*v{?9_Bc%nrVHg<UtT3bb<?#RK{VlVsd3%$HOD1F12@27mhIcFE~-'
    ')2_;=(O&7fMJDvY~b6cH&B!WP1zD3mqfgw2$)klG%<<mR9kf8f&ho^1K-'
    'Px`{kh@R(!S!=HgF#n3_wRyhh1mC@umlMN@192HHP_}Hj-'
    'F!UZ8NNZCY*9L#HSr#r)SlA}=XaeQlkX71_Bbrcrg6stW8m(NuJ19jW9#dP<I(A?cZQe4c&wbMYD|Jh>H}+!)W=U7;{K$HB$4X`?'
    '11!71<%cwP7)Y_9FflWsQ3&HNN=yA3wCKjS8#F#mIsaq*oL;{5RKEo(p=MWH14^~Hf<p|dj<7;`64f~KtZ}#<aK<o`=#?so<zgWD'
    'pJX1reQzoC-9asTl^^;y9uT{i{cEh<x-69m$n5ky-953_OmQ~6{VkN^1#-F>6)+w2urhF+tW;{2LW{~!*a{vxDLTe5S{Z-'
    'Dv9q*H}%uB##*_w7>LLZtVEwPC{<q`9-W--Ji5QX*F3p%bX?~7O_ZrJaS0?iT9Ce6!K*v>t`avf(Uo|;Fml1j7+geg`|H~a%BLiB'
    'nJ=L7{Vmx=M*C3RV!7b$$wN(59nFk?dl{qp<oa)eS#cY~UN@=HBnE+fim!;<n1Sb8fk8FH_X3SO7KPQ6dYaD+0~T198m_mMkC(=1'
    '{!@+eqQvQZDIzJ9G;COk=tpsM4h}|@g^0P_{w!{jzUMjINJl2qOk<kB7fl4<l_Uk5hNbs=V1^94vWHkDm>0DNH`UODxz_9ELSfH='
    '4h?AbdV8~KfeP{HY!96H!}}*U!Nrm8MNwarWKsK7Mpg02GN#)U(qhg*S|VR2rR5DCh}d7?znWW@pvk<A`_f(~M(A5GwmPf#RDaTD'
    'O^Ul8)?+mO3g+~^1MBd?vDLo6+Y#pB(KnbWpE%a3^T6BPyL0jQ)NDU~cesCa(oDWF6tQeV-'
    '?ax(AImxWTWx}$r6Of$f?N93@>Dlw=}TrhH6|yu3Tl_~0F*3wS%9?h!V1(y@qlnJbq3N%?b-RkNPl`ptY>GJWH^k#oM@(uIF-'
    'b1r>npLEY5NSD?o}_%n!C@dHrtIyfn9IF`Br9?V-'
    'GK+ia;dc<uEJ$o&T;0h8j7;emX;Q0h(VradiD`t#*k?2Q?|9BvvWg%8{=Wu>HBP`Ef-'
    '`rrz+D5&khRaT^MCpU5P4DG_RG(#typEuzMOxt1s15;K?Zn`eK%cB-`1Dy(o6LVWS{hZ)il2d%k-'
    'IV&X)RX^YF%a^h(p&m0%jEn4d9B}IOYS4bi9%*de$BS*R-'
    'iq%LgDofS@8>k0aLPse11tu)71@hnDMSyqe{T?y$Qo&t+5Ws1w#TFZ!MpN8&!g(R%Ox3|E_%GU#SHaAvV9;2(di9{H9F4X#zT(6<'
    'J7MRhfqkRR_^HK5kOpEKw8jG`dJbCed&({}o2#q}3MbEnGww-lSPIV~?QTNRiMzWfFEMot61Jv_fOoU@9A~3jcq*RBB}!-'
    '{5r$;~kvnx@i_y;$AYUYWDpI2GQTmtZqtR=W$XgNCOc>ls42SrEr#t)V<+JYF(7$(3I%>)}y8%WxssHl+C9s>8o|6;?`DH4b1>SV'
    '0J01hB3>yJz0&tZnPk#;fr{wmIfZ*DCt7LXO1UQzOeYnScPKMQBn<s2ND4yhu-Ikl|mi-*@C085Ot<{Q{BYWqMQ#tvt6d|-'
    'gE4`wsXg{=pEC6ZPU1CS$n2QXsNZ~M0RD^i=NNL4krRj&{oDmy-'
    'j9h&C_?3;@4}1o;Z(gt`1TuTWnSxnel<_M1JUHShTf8{@t{>f}^cbr~{`Q_vHy%%EuS*G`CbuxqJNN;NFwNhxOwp`QThVcNw@tLx'
    '*i+eGS1JKwgMO5Hz^w2x)je6`rt=_=3P6zT-R6mGyTX-`_52y5CEpZZ8ytd}){+T$sI+6BRH;rtxTavTH_^%-'
    'WS6QaJa2c>OWV?+*)mdTs4qM%M7S55VD?cF{`DfGBgW*^?LgmL&aqc%eCo$O$ofJj}c0WRi<4$vKq6BoyOp^DqR3iuhA3nZKzdo;'
    'gNi1HJLv#x<PoU;ov~=}}>Z4nmATFU-&Ma0Rn7V>er1=AUC!O_hO5GxI-Q<ZaC>tKG;?|LT-'
    'k?qZTQ>ZOU;8#=*H+bOc7H6a9v@{#AQL8cNij$6vM8M>X&YxbuZ^ae2vN-fi{b(5;<FmBjfZppxX09QT4tIo0@d?5?MX=B>%c>SD'
    '6-5%Y_#VV^T27phlrR7C=V3N)1j8EKoeRdCP_tRI!P-'
    'QkL<rwKPmcvzuZ3Ue9LNom!(72_0no9#uvvi9G1{Z<h(^psniDf{)O9iX2@Plkx_1G4j;kl@glWIPB^FaYT?a@r;*o~3|5x2x9wp'
    'jsL37(qHXH|K3vm^#p6?ZQoNL%T0Gm#5fcaND~$gS(<Dg!R6om{~9sWr0Sg$-j_C@g~)B-'
    'pyVWpZD1WlhDUCZ&AyW636*H?Y~`lJ)lRewZp=(GKco2kYeA&Aim~^;(|gw&;TQK7gqfj%4Yv^l<WNwMR-'
    'f6mw2<z|r{&LeJ<d%}#Al&>W*Ox;ByVTvpYL+=?B{a>8nhufgF>4PQc#r_~nHw57p);^|Cxgee2pX42t4HB8rc)%tnymTB|XTI%O'
    'F-f|2qa7OxP%yF|V>7OQ&?!`*yU!^28zgH{dcV7HG(t#B!ooNo*mm_2>3chobzMYYmkKfVddpqG#_|C&K@^1KO_nnq|-'
    '^17YPp<aKVfc<yheq+U_u6o9|LWlC{qbS<S?loXoW1|tyE=S++&=6+A<yo5S4U5eJBN37jKk+oF5eILll^w*-'
    'TmiLcyQ|RN6+`z(Jmh!+<kX=0O$9^i}38p9$x6sW&OT;|FZSy>dEk6cPBc%-x>Pvom=~R_lD0NyfYF{-#tG#J%HEx_~3Ns^5p8-'
    'gZ;gCh<JM0engHRJvrTj&)mN}xVv}t==sjYLD)Wj_q{t8?)|g(o;`i%k$CUj(c$R<d-'
    'VK(?(eo9o!mP<Jl(xGckg%NXD4?aJbQW=yW{rx{@!8ab)CVp6Z`Vuxd-'
    '>cDZCFpbMN9{eCN=m@4$UNIe$X$b>DyQoj%;})!~?59pZQGywiCW?wkAFmhL~eb9EHjBd>dwy#L<$;8|B6dc7wj{LcQ<PWwH27`^'
    '}07(RP?fqkkUKHtZVhX-+|Q#|+1b8-LP(1p)Y?|sm@c=qJD<99pHpPj(9dUqn18XY`$eE*D!r-'
    'vQv@6%K4i+hg_+ur%Ry)(FH^<a15yD^WRjj_$Uv^91qQSW`iI#>Svvw=GP)M!Jy{<B^9PTe!^?e3fK{Kki;?~ae)86P~*>w8a*@7'
    '>vNJu;d84R$QK)1)NXIo#R5YH_pUggfqd=kk8f`-'
    'b%=?x7s)9K+4k?j!R0y@H=|ju7k11wSP{T$y;wY*V@uhl769hy6$u4`we{a>-'
    'EWq_jm9u_{CzAh!!DU)(?@)ykU9DPDY8cE(XGzzklHvd()n(WJ>ux7QBiK(rNCZ;qoSf3$+zei+7K(hBqUYJpKfdEKFT%yl_@<WT'
    'P7Oh}5Mm12^Z8;m;J7GRo=xg|eGkx+R;>iyzdSXGzXvX=8`bF!{*Y?B;}3SVw@_ZSeJ-lF=LeAVc^k~9ZrM~{w9c21A>GG_7D_l9'
    'w#44N4@fz`2^1$;#C6LGxQ4dlkJNBv<^k&HJcqo=$IInshT^<+Fy-'
    '9q;u>b1wU)95BH3EF63t3gzfOyc7g|DX~izt0cG*RTKg^>3jMzBR*w<l(4^Xo&(E6%UjvMemHyVJT6i0S6+SK{@2mtOsySye=QAV'
    'V@eP{q!xt+ui<Kn-'
    'DrJAn&~DP<MA?v=Wv0JZw#O;$ge?7xXW0;L%j=U1(k!I6O;OBSbitr=FZGae;f`peK`Lc}Th&UJ5lEl>ltoa`W<+{Rj7--w`|8b^'
    'lHe*09=67xu73)zXRD<7A9L_`F{v)cJbS?kT;6^Jq-~I~vJYF_9<_3S-zeX!K@#U$gk8t-'
    'j6C<Rg@G_h+?}R3L7?zZY&VeaxaWkZ}**F_O)V2&`VI0+2-'
    '<i!axIvJ4sczUgW*Kn)LrTbl3*)dF1*?t!Do47=P0`ad#7j6Ym|kuMXm3NoLIWg@#R(MzJ<pSB5p^6+^7(WAYh^_{d)eoZdg-'
    ';)y+Sl}ylY?es}5}m)4p3O|o@CHqrFS$I?GKfiy732z*u!DeWLI$X0WdxdQ>r6A42u$i3!lBkHjQ1|BS!A0=eOtm6aWqQWlfZ9zf'
    '#<1bv>QiBf(umbREd$T=RWf$??~0lHdGu}t1?3zLb~-'
    'P(Qwd$<qw0UibxMW5V_ah@*T(ZxM46e(A|K$@KgG(&A4X?)AHT&TmDIQ=@cZmI=`L2#WhtjqsWbXRZEeU9WUE`h?AGRDR5eC&1i*'
    'anO`8(Y@tYGeh-?z#UPfl{1}2$d!29tq>E~cO*b1YviCe1E9b5v!Uz1ktikJ8yZ`mC+;C0UjNfj)MN9{tnW-'
    '~kQGJcS?I&6bK6N$9KyQG9Gx55&`U(&C@1E2i?4O>j@PhFs@E&f5bJT+Mml&KeYk9uSaSRhN)|zQEFd-'
    'b@(}blv8j+?%Ml9}$Z4_aa?{FU~D*m)Q@K+fn2`zH&E<&UAM!JtR+p(|Au^Tlb)y(QfgE&kFPXiff;Ndng<x!qc{NFQWu%F~1{di'
    '4ez5!<eZdGJTU~ptDOJm=g;e=B2CzCQx8YXdd$Je<a4so}QgeaH$yT!DI)`~i4V5uZF3=Cuo+=R&ib3>{V%Z8~Y5Xc8ojK;NtsOM'
    '+ND0QveRhTDj+j0C#>tj~&#icomS>?+@c|0LI%;x5udk)*VyQ|yO*dxSY<{gtU`;N7@RpEvXwvq1GTS~L<9G|Ae8aGAZL_EMNuYu'
    '2@nlXBv*)Yr=a8(5D`04pdjA_s#bg?tyu8Se2eDp)zP?hl?4V+sEe~F&BDF7s<jmkLrNL#urDLu1ckhHXHE#1^sR0U3O*DHmcast'
    'baQBq*}k81J8Sn7YKs&sQ%(|+WS!YjC+2}@ZOA}R%+R25@<kz@MKrm|FuJt}mVw3-'
    '3TwYXg2SWR7Wp1JNz8N7RH&#OHK=dA|Y2<~~=^K5kzO{ZGUxdWFlK|vu^&_q<46_-#9aAQ{8{_-'
    'skLx<tsBo22B8;d)ZB7ID$8`LBk6Sl2!*TC{@LNyx&kEsuDWByj<*`H-'
    '%Kl8=e|27@6ixnZrZ%4MKs`2F@Y_7?4gkHTLdPyBaP0yoY+!Gzuc`ioOuwQyfI~+G`Zc~CaqSQ1jGyT~_C4vy&u&q0S-'
    '*wV0$_f6o5PnxvNZB2AWKT&y1NRPaCqp@?63c|5kKe2<r&2}%26ItNxZVw8*vkf^^f4TSaq|qL9Bnabi>sH2kG^+wXMDQ1<rap|U'
    'eS>(vI7aPwuByNrvKsNd;4pu*fV#h!t~|NV;EUCK~Z}bk=v?lS^iaZWlpcg8M09x(`3|ez^GihBr#zz%W;Y3>4a&VJErDZwyT*sw'
    'E~xNQ!@LjWins$OVWR+(wfiI7K1bNZ<RxoUx;qd8qOe{F}#IrkYyc3ou1+&UrNrT!Qi;W0aDsULjGA;WM6zR`3k~WAbT<N#_<E&<'
    'g}c7<k`LikJZ}JJ^DBmBF3SMqBP%~-'
    'mtZB!_2@NwvAGS@Q>2GaqT4Xvi!Wtsf2NT*z1OuQf=U!)ONoW`qEUR1jmzUTFdE6sV^C)OlYp}7)W2r;4cF;N~mrcJ`>=wRXRmht'
    'CA3%70Lk9*nu_|Jb>wvmQ}|+zlyTzDaEH!vi@yatBC*oEN?rkSN$NIza$W@kASHC=TC+Qr{}|i=kM}I&)Zyqv)()Gc-'
    '?!wXHN}Xfv}!Brg(apynl8vIy~VQ`@6084^H>2{k_Y++dJd?56<~v$EJsOlXI{4zIk+ae|WIlK0l^s&joe7M_2n72d6vu?{a_dS>'
    'NlPbzRni<LBc?&v)<!iFkS(yiZ##w`+7<bzgh>Ap*C0$A)+Rtaz?F1D3&iJMsa1+2?!o;O-'
    'OS@cFys;PjbOf7Bxvd+*rZg9ld+n|s217TfRGD1kB7kDZg&v*yDm56=SgwEON(<;A9m`u?@@DZYzp4zxsV>7=|7P2Xx1dpp8wua?'
    '})(dM|=a$a$-JTfaQCtPjbOu$*Cc{<WlC!#B2Q9BUr1j9trB%@KM3@KKTYITy1SAnEzlns}5aQ=((#?5MmUjlv{Y3V}T|G?9qk<-'
    'BmM)lgx&Te^{x>qUWvpzOquT>^cpWl(^vX?6NWM%>E)Zpx^w#`Aezir;;UtvZ6CE5aL%q|T{IugxDryOO-_f!A_fz)3VLy{>Z&6t'
    'Cvi2=-'
    'rUdc^sl~eq`(f@@rN`eK$94fo7ujT4PmpABIX8HMkFZ8C^45ftE8;B(BfOuH%MOxUeyWv&FvIX9AwPIohbpo*T13mB!!=R?FyM`&'
    'i7~+;NJj>pedj@X+4g628fAivRW@9NH!I|@Zca})bLFM!2fo`q~$|IL{{UW@~{!%riDuqaV4=n7aVFZC`Q%4Vk$1NhT2-'
    ';=BAZ}oLzLfu0ccdaSjS*4V&&Fj_e`5^)E}DkP-'
    'e|#32P+dgjSJY%bT~j9`iAH<y*IwmwDmWJNw=xjO|wbrx(<Ko<PF*LnqoMJ8aZa>yLnz`_47{dZ>E0QDXsI@sJ^1X-'
    'j*i*_Y~Xdgp_aMl&qjNBm|6nW>98tm<`QjiE$nB&?%{A!BigMR24awGkfttnsutJv3S*8HQTY+EM0cnIGmjzj?O|?&V%9*jw9gQ2'
    '+u9xai(WB;>CES<&4nlrnMa2B2D2D-E}q34v3}-8*M{+nl7XRdln6Jn^x*B<qH_+V+l)>t5g4|-'
    '8rwoKU!d+Q2RZahpX+XjDey%ZCRNT(#jl+qjOd+4|2S7cX#LUo3+QsNB58Sp!wNe?arf}-G^96addL3O<t(q_jjJ{-6RE-'
    '43za=ZC!^H?PVRGC;xD#jmq$=jJy3-'
    ')EnP`*qOBWQd#^~n2+tKHyFk%AtA(W5IThetr8kYk7&f!FX3PLsM&`pF*gz%&GNWmA_lnFX}I{wI89UQ)Y(Wb<W((s2ABba7|`V_'
    '1P2W6>%PTcjWZRZ&(vI(S(*Wsv*bQl`7ZrxH93TvIKC8c(payZ)D7d?QGK_YgfNp5(_X%Hn1bqzkw7y&PuDoHO${~;s!3G84Zx<8'
    'T>om>x^e`lz4*?HZ_j9rf4R&jaB`8hWTj6KJ1pqlO0rSsNP%v0Fh=;&&a?y9HK{>0n-'
    'QULFEBJPh6!xOoPz`48Xl_>DgB`mqlWP~uPKhok(LQdqgA(!3ICJAN;lgf7&I?MM>fe2y={VpVLO2>VB+aQ=jF-Cj)&*&I9HkjuN'
    'EvYb#x=^t4cB2e4m4Lul#jIT(b)PqORTSL>Cp9Hl8vqj%6o252ImHI}u(i{n`N%?cIbbNmRSrC|%6dlNZQh@&%np;Sk)&7^4tw<G'
    '#F!$yFgKC);K(a?iCb!!Y&wn{U=0y#IJFQ#JW_c+UU*`ls2epI!gc^*_VEpI!f;_U4=Q`s8~VyiVXBcj~sCPOJxE{{eWl58%Gb$t'
    '*6XF<(opmZve_M3Z`=V^WWLa&;fGX&)ay-7+9Iz0gr_juH>eDcIH#vN7q!^4Oh+0^AN!dl-wPC&pqCM>81WbR`7{4ZLaG6AzoD6c'
    'Fnu9<(Aqx?F9UMw1q|hR)S(gIIj|wk1r)eUIy!rTf0d1Dk3>a9^Xo;RV$84R@Qx9-'
    'Z!`SX{FZ_)DXaq!^7%^B>@vuMJSWN`XbgB%H4(iee^neMXsPn7)Lq-'
    'm<~|w87=Jz)X;aH2keHl&eFii$aSqee_Lq7Vqwzt`k{&g>VRp2rY14C}Ydv5HbiP2|NxKs0cLfy1M3AIvS(~H3Y%jdr1rQ`^v`rW'
    'rlwED^)c6S&G?3^XUuN+yAp>vASW@u73_z)eolGAPSS%ti%5&U>5M7&ryP55SH>~m(jQ7B@oK;w&8xf`r~mYF2@SzP9)5h$|WrU0'
    'riJ&X&ma~{nZO>+z)TGd*Cj+DKtfqTy#1z9yiZrui;pBKs_D^pK}+SByO|7F%0G~-O{D&VKf??Z_C)y%y<kJj^d;ZTT<-|Z=m-'
    '2lO!3&;W%ky78qyn6x0Q44dJZrAeY)CXfwHSZ8&*bIg(oV(#eH{4gl*rNy5Zy&2*cm=jy(k#_iHJ>jNHr(UYCFnA4mSp_=qw?7hX'
    '|yHRR^3ss(S;irnY`7?AIbFQT-'
    '!&_ydXZLqoFjYz@H#qET%WG^M)Xwsxrc=++IFpv<7!K2PhufyGs1?{jSvUMMwG93iOJr^asq&egV)D``RYgeEEb92Ze0_ZCA$nM6'
    'xIka6jxOV`RwpW`oSj_0KXGXCSI2|PE{?}HQ-dGQeAJ22Z3K<LY?zGdf#*YK>LRcN<F>^d$2Pe%x8zn=tMon5RW3~-'
    'n!kiiJB~G6qXW@hbi&i)x0nR6iPa=%m|3eLS(2H0;Cg{(Sq$t53Kp5og$4F3CkB{h(qyb+A+CQ_xc$#w{H>~>E{a?%4_+NVunhAy'
    'P<PWs$bmryd*`wq^lauirj(j%3$$qsrn!W14Yo%bxLiu#+eXASt!7JAgKk`SaDm~qn<Y$8w{8%0o4sDNB#*SEmO<qA#!~Ccq!(@-'
    'W6y$|IJJ<<9$lW#XHzTk(@!rj&-6D@wN_cH=c3*jO{6>et!NM>4b#zKZ_v4KQtH`t-PW0HSxz(99>br-'
    '=dw%Y03%3Di0gXL#rx1pQCDC8v*P)C@lB-tE71Eb=So7N$Wqt)zN)<cB$bPVvG{jN$+k$F4YL=%n>)^wLh#kvvdULCP2nCWb%?Rt'
    'R`4yC3fr?Z!_sw}riSL&9+tFlRj#b-TTRmqLiQh_<j{-nr#-'
    '1W`MmHlalm{9SBce$k%e{Ufiy3BQ!k_Fr>{};+eQ?2p8tA2q1x}S4QRfiQG&XZ#GpE}h`A!MW7|Y`4NVGaXxzsDg`|$g44r#!AT3'
    ')jIZ8f6UUy`l`Upv=Ui?j_MU@q@sST0jS96$PWH9o;p^+*$L7bT-S+@8mqeZ`WP&-n4Mj=dYV-'
    '(s(S3WHiOdG=tcW6nF@79dT%XJ2)G0K?_)!si##F5yG$Ir;=@I<_~GdvbYtUHoB=ZDW9zHb=dp1u2wG+R*|UPU<cONtFnZeoE#B6'
    'o9>zi$&2ladbTjM{9uIiveF<(A1bN4l=Yg>W<>0-'
    '+gT$GG5J>CE3o=lc6F+JBACCpuEfs97H5wC9&b3PaGq#gV1M&;>JQFzl_<L&<=5gRtWxP(796g%>6_xyA?s3zsvn)EJ|h2{tbL&o'
    'NEYXpn7V7RS;Z3$Ha6@K>TZ@Y`Y*u0>k_-'
    '(%I2VHT&AgYd>u5>@)0DEDj}bSq8H<pm~GRPV=Njen+cq`y_rq+&)n6Xhu0%=9IEiLwh(MJhlq!(mCtwn$`EnuLX#Q=Y^ctd-'
    '8P8v4N~8jCc7mQSF}4&S0WGmLz!16;Zb!bGqGC(x+r2#uSD)Er`i!DKR68gvO~&6n@EM=)Bl^K)X%PEp!^^STZc_MJ+GIXX4Xs_I'
    'V^NtF^e`y>sLeUW*rj$NpOO`WZJJHjlYVrW;A1L|edk9y!awVTjlP>;?_F~ln~@>5(f6=-'
    '&1FQ~P2amLD#nxxosn{A|n5yNE?{FJ0EP<LgrmBN;o`g~Q8FMW)6zATC|xr!>mt_y!8!cL~2KDj=gx$W9{4y%R^f9M9YsI`0prPM'
    'd{fZ7^tq8zb7zUDfxl@ik-EHDLTXex!3F0a?dQh|JA#f>9GF+kTv;Le94UBu&fJ^fr!N3$9n^}*4}?$OiQ!Oq>oy_1uTl{*m)xgg'
    'xRJq#9WUY5ve=h>~h(55mjkV6@H9g!r84&)|`f}^vN5ZF^O5V1O+gvzNf^6SF@&n_j;%bjA-'
    '6>A5_CXu4UDDH|*FOpfy?beQeQyz6Haq!(Vthgd)VG*wDRc!=6xc<rYM}@G*C`z)WRi7Tv*2X>ZYzK$OVf(?=mQ$x5!;%&+qo|#p'
    'sHeM9=|I8+d6u;2^wMzOMdBjntNoeJ6xvD_UwsoRc+ofb>r|x~_um(PU2q5-'
    'QnzfFpqL|t!PV_=U#CtbwRI21xoP=ZX4ihCD(bOf48yhgEjU-'
    '1CR~rX!r@hr6CX@?h|3Wa!~2kqG~ETxX2hiT4z{Gbnn+~Vav!D$JHIl2xs1p+UazN{p@1VdY$RSRVG|%GIH2H#8cq|wZxejMDbHs'
    'UDK^8g*iuz2RI)0?VSYYzW!y_O0du(IHA`aBNjI?WNKN*ewAJ$_l}1X0pSz=iBFrSii}`{NRS@@+75doOO(q?@l~k3uv5DaQtIoI'
    '(%YYXvGA_(CbVummk08$h<wCO^hieA6M4$^WwhV8(4JK34-'
    'JF@Ih{{^S|J&<Dqw^?^{5t%Bq@uSZ^p+AyFv5&gQBWxe_+GZgObh%!;&_@(EmNb?bfn>VoLO!KT#cG4u)UE*LSJ7bm1ee<Ge~^N#'
    'bzcY%vp{W#EpjfzOH$;fH5n5L<>r)d6pmO)DH-'
    '!vTWsrs#3ZBOv5P;1N3+EHD^vS^RToxyI$4BW_gO_+Us*<OhuN2lpMJVu7a%2ERJA8!mcoqn<_5%;VnvTxw^Yp#t~gCt|vO#sJK2'
    'v-'
    '#itgS&2b5rx@gWWtel*Q~T)!XK}6U1{Rk$VoXkI6(}q!nE8af7hxDby8fr@kFP(1;ruVx{~ec)f4Tm6CE{EasDh7M$Q$2<17&XME'
    '`~c-XVFwNv=q1z+}mZ&Xdd7QP0ISB`#nFDIf9DSa{)7h&~`a9#r7^R3}Sh+)2%mp*r@C`J&B@03q>5`d`Ov~awvXL3a*5aX-'
    'j7<HxN%QCfSE@m*7vx_^RO|Z$Ye<eqvF^i0<$$5ql?39`7AzB0#YOGj~m@AFp4MhBw3aW|^5EW2IxtfuRxtjy0>3nsJGChv3!s>V'
    'r{3A$uEZt(moqVO*LnPorwvcw%tZf3ISsnc+KCYJe~E%T=KQPN-'
    'F?^U^@^AC*A}PT=)No6v@|Z=)73Eo`KOV;<ZwS4jMFE_`ZgL^w?2t_h~K4mKcID4ui!>T|LU9PEdwMV*3tzLk~V!E%nC$!`(nq>i'
    'gp_%GDp`z0dFi9Uxc&m0q+s9GN@Wk%`d<FH0m(hiCqc-dB+4+<hdaC!S6D^kB{1y1_HlgcS8SDk$+lG>flP$oC95Md)%wOLaN7e-'
    'vKcRfFh>)lnwPy}TgNa@mRt`|Z-'
    'h>geYv8|jy0@o|xwUWV%<p#G1PF1m$lWh>URMI^~tl03?SLEuX@La+@qH*ro8fT8LIlc@u>Pp8q2pnK$ImhB-SV8}8!lt(jv*OrA'
    '=<_nj3duUL2?q8EJm8Y^RSddOVPBssEQQnaqQ%>djK@)oe#;@;^axz{p1f+!Wv4ZHIjH+#Hy7LLt2b36;#kaxXX(ZPoK_Ss87O+1'
    'B;7#P@f9MC88dX7+sgrXTymY8zNwj(<-'
    '$P4f^Uln4J;+!3`{`+y3N+|Q#BYD<2K9nEb{(uwwvI`MRJ<Dt;FPfo~tBUusG?=;+(H3`jU(Cbz<4pat3hU4Zx4%mgd_o7y``pHD'
    'O4pdCV46m!@!K$@;P!!(*->-@LgXKP7TpD910C>HnR|s{hrLFCQ-bJm``IFPFgVG8?hCX?)c4dm1cvN<h4hn58hqAteO80|i4l-'
    '_F?05A+{{`}@P|@4-'
    'a)$@Ra2U;Ghr(%0H<Bbi$?QY=hYo{N42X6Y>CGda?{t$?KBEun<jlrG=om}lxnU~!E)RBBu|q~`j%1!gJHkzGMIrCo7OeGPw!UO='
    'p@;4g`XNpsYzfQC=;?hSH)va(EkT{PJ|5qAm&H7=NKyrD~->7H#GRQG(sec!ch-}eP96~>kp-'
    '842?%f%+2hHwvYZFkt8IcJ`Bp^kdP{z7JYdZvP6rMqEIbi+a3YMFBkO^34Ev-'
    'r5pEN(9+@nNu!>W;xQOZZ^%QDj2*El+b@OLyFWTky0hF4<XO_mLv1Ap6ufnp9FZd@z}=T3Q0u(VuecEe(pH>$loJQo%5E{MOUJq{'
    '<&N!5$R8-'
    '4a&3qdw~1fzsNYCGc9&P$>k@E~Wlx;+2|nP=qZ#qR<WFr5Qt%R*9#6chse~C}CnygBdHR1{m`^ml4elFySI3L8>cL3v5d|T=&6(@'
    'hZVFuPM&53XtaItdQ<YlxC%9(m~W$_CpG?!Qx1igiJ=;MEaFxL2pu<4yMu16=!-'
    'DYX2FS6(6EP)4~0D4#+UR4EwD@lpQ|oxMbWml^$D&R?LOMvC%@b;-'
    '%+(x3AJeQ7=ro^Wq^Z>+(5_$K3n=bQuSVK(}>4EkwF)K!vjj;OiV*(?k=!a}kGIMst6d0)%mvrA$(vAY8q;)xZJ~wdn-xlzlVUl('
    '2M#nE1Rnel@f4=Mz1-'
    'WK<n245Q;8q{7ReT>lZQ$j^#6yUc;Xf2LD6v(&~&^v0t6@{HQw2^cUNOOXsFZz%Kqe+rM~W9Wqs^Ibtuc1(##HVRw=h~-'
    'imt17vWsrY_(COxuJgodE7);hFu8ySltU&Pg6Qs=6)iqV4wXn#sqIlYTKyuWy=nS=v*J3KOkGQCL*rZdjy3PwmPV5W=Kqp4%nw=F'
    'csrM_lMVmhWNxum>eWAb|nj`XV+-'
    '+>vO7Q8L1Hc1AfS<SCnS=2bbd)(YP+_@dSY*jX4aEDvVBU~P}9O8Pe=5fI^=zU#tg%N1n@tEt_mS=lrRl`y#g?&$@={`@Fp?^fgq'
    '>{-%c1^QD7KPPES4wHOE$U11^GiT%!=9tT8j2}SEV5H^3p@t1G(lGKFd&V)y)%!UKO6bS-xxkPc<=esk@NnOZnycQ+ut8O4$O-'
    '#k9+TX?RU?*5AW;m8Sm{pC&s~}2gBWqXS?0F&F;R_yAwW1RBtBXm3)ip`X&5(?HfbU2?yi19P>4VGrXn0p}zsg@!xA=B;F!rL)t%'
    'qm;VMs@kiG`S>XY~;E8*}Ux*_wVc$ap(rg`?tUzzO#AiMuE|I2ZZ%0M)?-'
    '{Ig$_IeeM%TYUErbjfJG}u7T>6%bhYR2{JUuzLw)F7JP|COnlfmk&7i|nwgIlBBVg|<fmeX#z+$X}KjwVdkgDEZo%@&5Q84eLHH3'
    'G-'
    'BS?MbBEExHDkt)M3svu7Gq0#vuZWp$nPT0q)qslDDd7kPec4JwV>IYFAB`rBu{wKoNDtH%@W~E{YvNI6t+zTHYm3A*~ra7Ooi<bw'
    'w3~_Sz)?6ydn$2Hs8OTKy*w)WGkt;g&B<a)x7;2rdQm9LHEC!<}X{Paj#^|agT-Qz70YBeviTDe=_0zB`HPz@ZZ;+?sj^foBK;x2'
    '~)>)SlhaT%}lo8LCOBkpD&0b@Z?fT*@Okne?HEM_AJQ@r5<0xr~Si&DWz4Ku#Y7b@j5+rgX^?7X>R^<ACA*5#rJlI8l@MrUe8=gn'
    'S^&;sNqxuE_$9fPZttv=%@4@HHVQ|PiLkc6-+WZZ=RPd&H80G2NlB}+{53X=#ooWi$t-&@-'
    'z>YSz^gw<%4IIIikFg_jt{?#~l1nsauh&fHX~xGB%itQaBa!_hiW`I0u<Is`NAUKZykOclzHu?`k9tPz$A&d-'
    '8EwktcmxB=bGu2%?Jf<RIHBG*^sVy(DC+b{8c|M5e?Fe@OCoYBM-gEZDI#p@Seq5LZbD_$i_<n*Pk61cC&t4Bez&w(!u>|0t^LV='
    'yZ%{WbN@G$^Hdc>;4uF;_{QJHEYv@!P5zq&8oqSUnsb9T?v+!n_7Ke(dU<5@>h(`%tq~Jl>Z&6dx1uPRmPur<r^9$|aoE~gxepfZ'
    '`3hS_NeKOU1%Qw+7TwUFX5uj5-xF6@gA{3#OzSYMP3vcE8<PfW)*CDhjruYa+C=hsj(3w-'
    'E(=7UyM%hC?{gA(K9k_To2KPCLNuuf{*%Q@@ZOyu<g9j*UVnaVUwVgc5=tx4kyn}qbGdC~phd;nZz-'
    '~XKcpf{#YHiqm~v7Xdaj###ftVnOy%Ifz5Zg_8|R`cz|TsbHb$<D#sYS@5@^IniktIyQ)-'
    'Sp&jiLgX`LdQz0OoUq~j2lAtaJ+`H{ZY2{$0(P;Ieknd|KyJ*@2<pX?p(Jo-vO$qPoLh!ct2Y%mqFNN?_Fvn<N1VA$mGslQgW^sp'
    '6YoG5ys(kt}R?TF}#vEWuq<~X5*Hz^}TCx*k8`>nbeShhhm$CE<ihUA)y<wvF+FkhICXL><Ja2^bZ|4u1fnT5e>TQFF8om+J$vrK'
    'PGZ5;ZG!5_@jZMF&rZBa`G%+sWl;O7h1)*Qj9=DDWt5gF*h)hiB*u7#W!1@v00lW028(t5+BF1zR8uJn}P9Wk1tNvYw>FlOZBOWc'
    'Ovc<-d?JC-rHL*9Sl`p*vDx!cwDB4hZDcDeiR1>bjhFMQt)c6W_&`1nF5?_cfE=Xd)1_fMY)?cL<j)!nl*=V&xMc^G)R{i{JTzQ6'
    'O781CKOw)fVtlN=nh2G1?$<k<7?+<7AJ8Q<6v4Rx^d-u}UpgWA#6)fk*5HyXx0xj;c1!P$k-'
    '7#_S;IxYhl^Eo4wEl*>M!14V+H#FO{O^us=pg9hf5xP9EJe$J2CY2~Qt**j!^g=XwvKMs27>v@vC<Bp&F&1DC%Hi@J?mn0}a7C)g'
    'w%1ab9{dgdPbCDVz4*D-'
    '3j10s>Tfsh4v*hKdPQwQuQ;K7ra6J}<qD#lS0g}uEYHt{yg@!DP8*cERzDM+mZ%kSev_0=D{E4U32X#|D*}HtHv~i&n}tB&Nl`Rr'
    'bNV-i%yuScFqNoDkp4~AOxQY^&Kzbl-Z+ZG^X;i%?@HNEWeSi`U`1jf>iAw~=$48shN2g(3oT-s^})V0lOA@$^Em9LEQQ#0*<v-'
    '2NMbRN4J2X6avO_Us#+g)O}qUlk^a`)Pz9d)&(&7=OO-'
    '?ZeeL=uup*&%@Ea8H!g96$rb>rC&r!fEe2;9MS_6hu3Rq*&3%jy3!`@DBtf^0$>K@f$D#8qLGRlj|dAL%Ur@xC#7f8LgnH%p-'
    'n$P?3UwY=}q%9OVY^_n-jZ{SQ^dhRAM!g$#Fq5`ePZ+z&f)BeYya~3C?FJ}Py?m0g))i~~GOvI7@o)#FHo>qLUBL=;dNvmf;`3F6'
    'X~V&&lD*`vh}-'
    'My<9%pVy7aAReth!c1Msk}|3ihqK2xzkRGj%+Rj^?!kWOR13ydWMo8jvNF&4K%Cd{eRB#1v`CRuK~IhHg`*C3i8!q>QEB8{SfyAE'
    'a4HUpCzex<1Oe?fx4jIsL<Dt^4A-'
    'X$F65W1NUKTMMLl%8u7&aYL>JhtxGO$AXzZXW2)zL2H4d2&RXd2(1@H?2B&l}6@H%C>tejDR|A5{q$oqI`MMm^wOlbuKhU2^bzW@'
    'imwD;DI~Lvn<asI1yDllP|t={fo5nd4X}<LQ-'
    'eFPOz+-*>5_wWi{>|YiDB@tdm;|Uzobd?B&%+!gIjy#$qwobT#hVQWKU#G|zD@l#8}qk8YKIP<DpmzWt4wQJ)lfU30+<R%bT`GY-'
    'zSnl!dWb<1{mmVf9DTTwTPwQiKOM?xz%ZLp62+o`@!4#1Y~CDz<tl3lo>Ro%KNl12)MXoLY;Fo~U+DwX0%zCHYhZV_+^mKP$ysx1'
    'wR1{x*0t-'
    '(9ECWL9hODbGu6VEhQrAzv}Sc*{qlY?Va&)^=ptl(5OehCufmD_wM0B|#nNgrlHRg9XC#kuIMq0%&+D)K%vD^|feZbnn5z>W>j)I'
    'AI&Pu-3tG4x9muqf?8{V(M^eNub<`rj2$`CBi(qp57l7YbUW7P~1C(-'
    '0hML=YA6mUy&Gw=r6j6MXSau=BDsMv<B}v!64zJy`B0K_x~@r&S(`D{&Z&1emwI1+WCt3DlABojCS{X0{D)=)oJBS!u;)CJ`np64'
    '4nC2RF&^vIZejdM5mULD(-RQ=b*<s4LIedAZxEN-'
    'g&Kd$<;%7@AhhYNy0`zg5~aU#wWI5ReaD4GTTXSbo~KS^EqoxT!B+<hkxTUSI@T;G2fVxk)sK2U4?$WfMEFEn7FXn4bT1{b^P{_X'
    '%!~3NoLsenxj^jUKri!r)P*UK=Qqudp~Q$27qPH8YDNX+iIHt1&qKN5;1E`&^|OetIExmmaz$0vwh2;SLh^E$8VAz{<n|N=@p%qj'
    'Aa%%{84sGacRbx$WtWz8z0rW({RUV{4N=MI-'
    '5^WDngW*;5WI{p0Ho=gdd69$V9`V$iK1I^(s%P6uhpw;Fr9>fHrlUv;D~^wLHZ367t%B6%*Zav||$SmtEb>Lx2J?4H*L;xbHkj~v'
    'u&YodLnS*bL;u&D3HnB9TV_UZK}bC?b~m04)O<iLAqQv2<}xG&$rG|OvG_V2#M?>ajs-ywwUamzML<Br8SySt<7dyMSZdIh05Df^'
    'l~bhUv5>oaY=)i_WQ_`5^5b_yR<E7D{y=i>7H!3M-'
    '{Q7n5yXkQOID>iqEjK1p5nn&0eR~*{p+au#L7<k6Qw%{531PrQwzy#eI&raQWnGt^wc0%t;KF`VV7NhRn(Go()$*Bs|VZiM8HS&U'
    '`97LZgUhwbWsQ%}Sdiyi@ov8@^F;fxzgR)c*IrPC?eY&`E$Eo1%RZnzfZz5tC^<@wB`)<yb$QZV1%~+VHy^HM=A7B^%y6~96RQRJ'
    'Rc>H!6a-Q(rFH_D)Fwv-'
    'X@<HUa+9_8xcbp0!Nh>|LnTWwx*0(9?LlkR{m%0j=W39kdNKf4dd!x2D@Z><oIsGQJ>1DbU@hoyG2VTi?`y}j)WE_id%0D(cvH({'
    '|PgOv$nq$404<61&me-'
    '1+&Qg^K#JrjL1{>9sr7OZ%3`8!^n3fZ$t<EsPv^Jb=Y2$wU;sYhub3f|%vm*7lg^P7hdV{*JYVXs~H?EB5*s%20b)1^f1Mn~5b4z'
    '>fAK`a^wcu|HOIJ5c!~pL?!zUr*jFFyNx5iC}s=^d`#KEn#R%ppdp*uqQhUOcHIuow0Ibc0#)U_>#GvDTP8x+<5N+X(?Dg6;r-'
    'eZ6xmA--F&YT*Tf~zEmI-aII3|uoFJUKWzZlZE1*%%mADnWdZNn|^EEiYb@9(D9(0@>-'
    'AjUY;uDU9r3Ah33Tw3D@6L@K;$osk3hz+N<-'
    '3(p{L8gvTyYlx<qNuxGl%z<51731ew*hb2>r7=X6M0a${Di=Xq5jXh|g<&Vaf0eK!1(4}N#H1~|H+m5mh3blKn4)DT*o_2C+@}A$'
    'D`MD=n-;0Sy~va9UH_-'
    '@Wj|A)AFP&Nm6e(fBO@I_IFuq7J+`AaNjYbA8a`LvbXF>x51l)9A$^nJ+r5kuZG?JQ(;Yo><ECSm8d}^Rwu`LOX(K$24+ekZhIu<'
    ';1%wi#Ng1^awu-9J_C#Pw+tbV-@HCE*5aH>bW_u){9GStqZAbyWcl~J=Aj-uS(0>2LH2#$j3nP>cr^EzGH;Z8+tPL4|8_<i5G$_&'
    '(qe0XpHrc=gNoA|iexFQ*tuY~mvbf2OGqi%4LdMx<P8)j-'
    'J+>l71<Ryl0bKSuUh69bFdTf`g@7$EUAN=&#;jdwn;9C`?#PacK^2BPSSuYLR@a$c);ea7o8_7Wldg~HbZ1*6!He&__<J-'
    'H=J&MGI05G=6$+hGWi6Kn{V>JVX8hovC>*z4AZJ(>l&~zO^V^7yV}um8KHXr1ERT>f;s~ra(iqo?#yyIRApzHH$sH4Bti!nX)oLI'
    '?^F;KRg*R?uqVFOYsIi$N@~4h@%*i>e2RZg&Bh?T$dpl`!a0D1L7$f!yl4{>#p3p7WMofg>2H*&=z|jI8z}PWO-'
    'M5_zX%nU_MJYM|=UHLxJiqKszF~?wkGkP`Sy05v)c)eizzZuwqAwJ`;|dx#Iln!W4mFqwvwwN+gxgdI;cK2FZH*&At1B&6b3E7Or'
    'f!>_K`I4D%+NW;8g$O_x_##r0!nOyQD(B`{7WvixS+n&s7a8_6T8c>Eu14v3f~frB`eD{7QrN>&}TQLn8*Z4@@f)HKSSS0*@eGK1'
    '*_6%=y%mUI&0YzaUG8RW?NiUAX~K{hEnh%^jViBH*&BjNtE^Yn^##`WHl)z@Qba|Db^ibm^#x8E~&;1J<x357n)(2+=THe7}+K`q'
    'n2Elt$#>MS6_U0hO7Idn!BGW$?qln>`u}9ZTDA&9?=t?(Z8vMy1!8XvJ=Lc?(sx<k#K$q|F+z||5fGgKUvKpjG?hLNVaTD$5KhDP'
    'K@5vdRA)n2;GN46sB2<aLZf$C{l@&Z)IL`E>rUP%oLuxQrg)@#Rb)coq8$(qb-qufo+E66<}r-'
    'Up$EGN#9M`jz*H)4r{rNxL;zJHd*dQyFL+=3Qu#C61Wf))^>|&w#|hF#*!IqBcq5_XL~&vpO3NoP@3a&1@R?YyUtR5T9cTY;z{Jv'
    'SU65g(Fw<*r)`_X&*Tcfi%7BjteOKIz-8bn>m2I;5>`I)3I9TYkUv;&<-4KVkuNV$#!Q_va1lH#0^0Jye0=@A>wmlcf3E-'
    'EHQ97^t=ofj5l1&nwj4xG1#>-@GmZMbuW>Bwc8Ntb-|-'
    'C(?%T3;@2lkvhCHCFXqKk70$K(zKhR{*Mq@EZbJ1&=i1chSW8CI)+!%@27XtyK*B^FZ!|+-tK-bA;q)k1866&}n3j&XOlG;ACOd@'
    'n*NGp(vp77!=rt7b@)K3`TZ+Q~=^<NvjMGTAEhGm#rVCwgVaa4N{4iYrpW;;tff}20@cW0T*g_>BKmf2w*McTb^bq!o6(t=VH6-'
    'OOEyooU`O3zm!L5AdOqEovYMctcJLv`CI4Q!rXv7NHN6fU<|;>#NWG~KYMbjr+J0iPGGJ&d|Z)QvhxTk8pJr#qaH5>li)Ls>AmQ&'
    't()b!~7VEfYannqOrhnpHJw$B3#dHT=$G?87&%B{^OmB!f>6D_*|I-'
    '~CRhVYos^_$RPSVZm*t2<a3|bu0C^Ev_B_aSXH3^=`~msVuf%@4^O^q?U3W{Pji<fN7$^Qa^6ETT%%=Iy&3iKbb>*6|Hi{3}a0cI'
    '%OM}WzZf!I4++yOC^Y5ajd;QAKLu-oPj$Zj#84ut#D9@wu4nW9S^&*SL6p)RX6oy5~x=%tI?9U7t1W2T>O@W>;Px15eF5}7Ci>rR'
    '9wxo|DhI7)H_!k$T-'
    'I4zSx(mTVW6kuP=AYeab!N+EQ~|H_*68u++`eHIu_ZgWJMzt5$beqhMhaq>eV$xJT`m^WLq=+!OGL;16OOhGj30S8~(RrDq7ua6C'
    '(c{?#?da)jm?u<N;$G0MwnvOf%yBon#M18|9My^&u&g_RHVhEXb~ef+>;rgb}^UJP3jgBk{15w_GN^F7aF8mFj1WI`u8;OuHHGlb'
    '&@1~Y|UlImPVkUmq0E>#=;?NlO;7DD(L9<Uu@t<_Y+Z@vE2D=jaubca~Whn&TAW}6;Gc6g!jfD+9X+|pdbA~4@A5}4&E;;pr{1+a'
    'JX4dcFSJ07W5TAT@cH#L^mSqF}7>Va-+%ye~)JMgt^*LO7CXTEJSoA|y}LG4B{ip~mwm*qJdn93$4n-'
    'Jh?X$Cs%o+~>;{m@KnOC@oP51~rQY}<`B*agR85m<^xE6`QjqE?bFua$i1?>ebMn`c$~UH0PlisuTe(((^%)DeERpG}??4Eab_<v'
    'RQaGFre;`DBGH${lLn9`hJ8xe5PYzEm;S)1_l*n2ACV5Q9}px|&Np0&72pGq=!Oyo*`}tGUMJr7P0)eJ<hS2i<1e^DD^q>?%>3Z>'
    'BgrEFwq~6~9*C`@dE?3;#Je`1@HtzJ@fVD&~X0x0LYd4W-HB$*dG98V+jUEk25-'
    'jI{VH1({nOV2yHMy9#8c<ha2S0na~CTt#u_jKCl8;J0R+Mzyd1Pg6;_-'
    '=$SUbJ!SOFJ3n*lvP(%+d`Qqa0fj4RwU<O{^=#?JYzSt&2<dA{SelXpj+=oi5Fd{g|t-oVRz^8{^`ymCBd<*h-'
    '!5TaC$GB@TqKwGVczrz|`5gr0D0@{|t83Pjb{nuqw2oVLj35ViAc^QSN66?5_|yS;$^2PxB(cFQqjYb*h;AdxKUlsy&V3j<0msZd'
    '8BE3tmWkV`bWGcd>u_8H3;=^q4sn#rW>WQ8bckRp8E5v(me<3MQf=MW?emW{Ppd7+c(mUO8_POmkZXU+#!|+>%l^nWi&tY8XS;?7'
    '*}&VVZ#}T&A<FtjQl|>4Gm-'
    ';ek~C{I6jh{(ChwibBJ$78CEaA}=aN&eWkrC2U<MdLy_QjoyakuaDZKxq8V#3&vJ5JC$GU;1@KTrRM3DoCpu`!_x-IxEPlmh`}_b'
    '_NHxP#u6J>5q5eA-'
    '*6bOE!c53D%g1*r5j(}^U7^s??mHyNgY&9spl?`t*+?_)ZyN+kjr4D>tWJU2CE%rUgi|Q#p{%(<mP6U!TIw_WFEE!dgs=&d|q0Z3'
    '-%m0!QCT{wMG_~buk{AJ%gybqNZ4H=uXxY-'
    'ww98p<mK%31V1Q(=+Mi6=T$}D%ka_DQo<a!?GN_A$@uBSaL!Qp)-uxI2!k*sX3Awn(bM(O@wb-TM?+=fR_4c9xZiah!&=-'
    'y(w^N7N30?;M7g1eB$bk=ThAcTz6a4#|l})oIkKm!LXum!Cab)6*k``X|7%zl?KfaUF*w199@Y~<R|S4Dp7LY$)A!;K^l>#@bsJ&'
    '$q#Bc%;QvOx*xz)^9-'
    'uFfn{r!>Dvw!Ci6%+w)5T8DO(zpH{M`NXwJ(xcCW^CHL2aCOg9Wmx0aV^*nw~8+&47KroP5?;%JWR*qBHXlv%Fp8l~a(ImqrRsz1'
    'lLQ8OdO?XDk;3NaJKvXi$rN+YrIIsL{gtN&Hx)xc25SHH6K`l**3FC_H8Jk+6$iUB4!bz}L%w@gF#EYH(~G<A&=pJ~GOm?mvY_ng'
    '4?9BNirYq40PW6c)LWi>j`ca2+}Ip8>POJAPXvZUjIZv%#w9$;~kZ)vtK0?l`bW4qj>Mp>Pdj}ZN*>OIme=*4$%OaHkVbf|Ow2Y8'
    '8<kZghYI0?_YLTe93Ge{>Mxh;DM)^U?k+gNTd8M@;V&TWmF!hj{n;hH0Kp;>}Co^1=qkX{A3m^G<uvp5tt&Rxg29|zsiM#g`jrk&'
    'y@_)Us!{mqNN$uYMWb)-'
    's$rR7TXG_HyWerZ?+Y>}lT(ZXI5b$j8Iz{C%_+T_@R`8_#NLH;MjDAuC>|M{P>cq#awW8NNlGc}3DSCl(CK5>NfT+JY8l2FIf99T'
    '*;p;I#uw&^oQD#l}cs1yQ!iDO6cq5n~(Md*48=ZElA!$kJ`<&c!4EF52mc&pizPtA0}eT~Awls+uQ4V|4IjP$2x#CmpiNruCyNoc'
    'bJpV)+@7v|nv?b?>*#z<EljuA;UU&cG*GIN^ouoVuPl$TQr?)hVF7u<eSLYx8b5*eRMaG$&NVB{xCdX7&xuS#97C19T<4zp%g0&~'
    'Z&`_mJMa<Jfk8=xFE35tj~42GRhVfME(s?c5g{Kem>TD;GTxcxP<fwpmr^fiR)=<|a;;Fv4;`(0sh17^L>4Nv2408>BEJ&j3SH+*'
    'Ke2Dd7!&6_2vf2)jW{P}BT3FK{PH;$068T^t6Su3(?rj!<Ry(R5mO-I8@f?BF_ir7W0$-'
    '&RwP6y|z74_zFdf8a;<KbLLB0W(F((q14oJWhWMi&oHiiI>%8FkD_XXu}2IhES$-'
    '2VEiTnB9=s%h!G%H8Oqhp5!(2JP}`lM>g#gxKm!RF?eOjfcrVNy6NalJc-oC6_yjLm2Sztk%k$L|Mx<6yC2!Gbf`qS7_mz@c&N9+'
    '+c<|NY;lu;`l1+iEa}n4rU12Za>+i_9{i<&M_r6Cx^G|o~+5q(c%4*=^jao^yNdX<(KIgEU{C?<)2*t5p6I9g4O4!nem_L)Xj|WJ'
    'uRXu8It@Y^;{-'
    'wj~}IyxD(#=l@yR2F`Dwaq;!bAByNz#2G7VHuG|gCbT_D=@a_B8KfnI@pG~*1;c!`ax(XTHk6(Nryz4ZQoTgJ#IdR-'
    '<{}mqT7caguO@<i@U_I_2l?D=N%nQqI71|wkdsA7R?Ly-}S6`<1;8l!8UyQLNs4-m+dx1g_BLydN-f0`K+rFxBi-C#;;LS2)dAP-'
    'q7V`~hX{P4~8n>jb*&cH>&vrc1<*ty1xh2MI9%8}@4%Bjp33$nbR0J=PUJD}#>4jzic~UQ&$O}Z?p8v}Y4y&27LJ8M5eA_TIlY1s'
    'SBGj*PxTP^__zq((H<_&1|NR);iEo1mjLrlaz~*|-_cUyc!d?YD)Xz(JLU-TUKg`cc{ICN5I3B1Vjjck^sZG1xqVj#UulzE%g{-'
    'obX<1wOffS=L*yY2UiYHsx$W?91ut<uqm(HXG^R-'
    'wE+MPBmYsh|yRiQg0(Hm&@MeNHPxGI(LDzND}w%kC0ChZ8U!b<CZ8}N6SgafItlfDeZurtuo((w`!CD2o-'
    '4m)TSW7^O`mtnT|vL*48RaT1>!@)Q|N4#jUcApTQuixL&h?yj(|A3_^#T^$}NFv2%{3dKLn*}pAnc>|ajg%_j$9A`UkPmwg>lu<)'
    'nfI!mP!*9+u2XHf>`645g?{BI6^q6l#p~B4^ps<6)>G*^m+q7Cd~anGDUDc;qRtRQN?EUNH%9l)jvhTZ-'
    '9I{<3tG%RerBiQj;+?q^*E_sJcoZPV0#ErOHp(CiqaLZq<M{wUfe7PaZ@!#3W!qlK4#Y%NnfOIoD^Zff-'
    '!D|=dJaI^s9^SQ5{wlt~<;5Ss3M(E-XVMItT016s~6bj-^R2ki??~_bj^-t(WDIJ)^*FwLG$?5>Xoj_OLj9BnOyZ4WdEhi2-'
    'WSHay|AWWzM{OP=c8bek9OYU^sE34;?31`PIoy3!>D*9e9LOp~SD@igC{0yIws-'
    '99?rd9U_BbUL#3`T)_zvR5Ofj^T>h*`4EQcrL_^E~E2D!0Tn*mzin-zH0JjKWq*qY7B^0cTJG}vZrabE_|W8ZQrGWJ+I@TJ`rI#v'
    '_g97^sM&P_oHE4dkX#a)rGo)!6+IFCAeA$*vt-'
    '>>DHZ&yaZqB5v;leO}{ykE0}BLt}+&vG7A^y2@V#kr9|5F_UI3F248lC%&V<?B=AfF)(_p)xQ+COT=%s=Qp<BBv!y4$x_vAvB|0P'
    'pMA{<JAv7-~EI)KRp@&vGm}<FnTPS9aq_5hf)?5}stRtB=1|GVi7m7A=7%yq1-'
    '6p~_r3d2R?3&9tN(0ySY~s6GKs|VTK|nN{5vlpya9o=R;xeZi((61!P!VCc1?9D6R^(B-vJ=Uz9m>yCux069Fi-'
    'c6QK8!z0(O%)%+@)M!=<qfN18;ZM6-m6g57qYxu&!=7bdUn+pf(7tv=U39ScR7<~3jyB>;HKBnv2lZZ^S^F?DY7<@gC{2-'
    'gcdoK_sBmBpy$Sgxy?0doV3a-A4f<$XF&tZNp6f9rY{4#u#O-'
    '8O^8q(%w)*<OK{l@`UAHEcOHGVXGVz*se0&1J+5z!X6R`ieXEKNLkH!czXA7$yH!En?2*-3xm{Ec;-sdK-'
    '3dCTx*mN3CiE@(RK9yx@k->I{pkoSYanUKMWfZDQ#t{>dFm9p_dgcXX#oDR-D*)8$p$u46l#1c62vb6`YB)UPz8ru(k2d<!nZ-BR'
    '6k5MFAjUxUiRzsOQnpJv!kT3Ev7SAJW+rIkO0D-u|(%oThl#PMyD35|J3)#(dIb6wlkq_2BEmA>?Ry)0-'
    'JnNEKNGw0J6f4vsCSTqYJx;vuh%h9lip2!Z~4i*`9atF3l=;Gz0(T5YT`oe1O5=-'
    'NrFg3wpG@8tCq~}pC%hJRYfaq&gRrNv^w+9<&-08J*eW`j@da++woIVlVs2^SRz%Z6sFl$>1U!|4u2etD4S}7mm@cC?B-mv4wVQ-'
    'pV(seS)XqE~9{ZKJze4;`bpBFFLf-l|?W3jx7oIA_Xx-XwiwUu~C(w^i~wX2c5^2J~b7P?Hv_{WyU>p!c2#;+9%^|w+L$segA-'
    '4D{2dG-'
    '{tDAE<jWHWuPR|;dZz>u<5K(U!21JjWj^NFr;rt2Em;D$y7M~l`sOj|E2*zwWzN2>!}ykH(6bOP>_V$r{2<|f{)(V)P(fXMz8JA)'
    '8l_#;=WZm5a?PZNwf8gZ%NQJ*<N@Ct&2H&LRH4N})CP*@QwN+v4birTq&o|{hXq!oGXX(5byW%8=&A%3iEPejZARjS=(mh+Lz3i{'
    'k+4=bEOMou=b;JzYReHL|EMe+91!>6d4KnvExQVyMTyi}u^FwIdOi@q1d@+Lj(IBT*2eJtGO<xGoZdt1NwX|vkxFcS}$p31Y`zkT'
    '@@u{bjg+g3|!si*a?3dMy=0oOl=A+3~&r*d_w`u7(&!sg69h3ZmKwZ@Z^$9snx^x3d8P~x<cz;jX^C=pIQ!B3wWPa<havalPfJJ9'
    'AP+~VDWQ53_<owR!c#c2)pgN&Q_YfH(>9<1%P9rdZTzet&w{_-'
    'm;t~OAo*QLdgE53dawnI@z>h!1`raZeTv{9+nW^Sm}u!6?*57SklnJb6<wD~n^-'
    '>7l$HR|9O#yn$~z<SkCbhCrEJ@+k?57((~BZDR5ul2>Ch1u*NynHJjmfNqhTg_K)ep+ix1d!p)wa2(TjB3^#yIndk@oA?e%ULO!!'
    'x|+MIA0d7c?R7ccl)iV7kY)nMiG7N=w?abPh@3Jq8?6%8KH_gv?MmdNn_T&bm`fj6n*s#8crXj%m<Stv8eHej5jF_hyw8GnB=f2Y'
    'G5T5z$^ywP--6REOAl>qj?G+Q`=P^vy{fnnxiq}2H20~itOfehy+~#vJ#^q{O&rqSza=D|H1v|cf?Kw>+h-'
    'bTD@rH>YJXuy%e5BIHPQ-'
    'u`fI#xo~XF^|+6<)28OSjticXBbjLnpLl*n!l%=W9$%Bu+qrXkRN8fJM}btix$VomFslAHiYZYA9+0Tx|IRVVc~KC^^cpDy#MsE~'
    '$H;E_bo25@E=ILrb!?=k6w4vK%)M%=Y1^b0y>zJG-'
    'x9BR@1S;qV7Z=X)$T|!t0u&9*#ytHaCDKbW^!gDw||qBs24xil8)$WEu@m%ZW-D;+&jMie(eN4CS|0|Cv0_e3ML-'
    'Y404<=z~#hzy8^EfsVs}TN#-'
    'f4ovq&)CYh;CDkzs+xy$|F#dlJh`udkePSI^Oq(rBq6*SNDD6|U+%TajM3df1;4aUNak*I0QaMaJ>*8g+j8Q`w?trs7Fx%kZ&-'
    '(9<}z|vMlLFhp9!ohgE+uu1pt?llgzQ5*P;UajA^5gAbEC!<X-s$m9anQ{RD0H!1vlR}?iDP{K`d_YpJSXB_^t|&-'
    'Okz}b!)`wPWj5eIT1G|f_A3iY%+VOx1&eA4jgh~O#wbH!rn^k!hOk4U>QLhS|Lwh7ljBBuHh8aJL2JW`mRBH=iF1F^(NU+aZgrhh'
    'RoyylY;Y4mf<*HG3IJKfy4aW*c|6{jS&!!M?TkG$ni+lT^+q^sYb3SZBaKE8{$ejTqWW_0Hv9*6f5N_R0wh6@EV2NqOY&M$x2gaT'
    'nM@=y-'
    '^24hPsou9HVMcw+mG3hNi8w6SmAK&M=;&Lk7!%mV~`CCU+bq+@LSi9oWKscu$qhtuytyzg|0Lqp8qn<9zVmtW_F*OFMHKmCPtPSK'
    'sz|cof_fQvyf#fpBE-'
    'R6qI4lL^>qVRs2|Riez&HxE0X(TS1IvmgDdlv8H!}GAWR5(D1uatLTLIO;)J_{grfHXQsonf<huTZYHg#jhC4cxeDee?&E_e36Dk'
    'c^T-mo#-'
    '$}XbRuq5p`>zaHVgae3+jXbrY)j=%JY`uyi+psZZ$zdqAit0t70h!1J8ot7s~<zMk1O$n5KQfH7l_Y_Gi{cysxBzB`on4i#evtil'
    'eVLl6%6F_|IakO2Rux;E{%SCeI_y{$W?ro>bGGrN7qknY8=SH<W>2h&PI_{?QDl-'
    'z*QmK9v=k!^4kal3lj0MF{n6!+x;`4WEVkFTkYs1nxcJHv?=i>%@c~WMu)QP0_$>WsV|gwr)wPWm*zLDr1Z2lsdLTI4c0Z%5ub9D'
    'dC!zK)fbt3>mS;Xln`j?eu(SdF?-'
    'ktIEF&B`PMC@eTNaX*O7crAi_7#1@0S&*h=iYX)(_Kvr_fG%LFd{#!8JEfWD#H<IYqP=DS~sI>rUXgV506putWhq-RZj$~<6l}y_'
    'rHr9d2<~nH)f0P>FAH#x{i14aY=%=gTCHBpr$6&QEG(|-'
    '*ocZW6)KAq2kzA&Gl4{Ea44!RCmcckYc!fK<xkm25_tA0@Fo7@f>fZ~5bdHw@d{6d*F8DOQD>=<D=x~Wx^c<<Ji%AOR!n&9_>~}l'
    '<ITtcXNux_sUSO<{>u9(trejmrlo?fQm2=(GI5Rz!sRZV<&h28~B_(Ksr5a7f&oCeGM~p3q$owbpgl_EyVQW}9VqxpmDFQc|C2(6'
    '5L?Y!>Tqo(79_MaSJiJ(q6sw5fGEqIedYt>=j`617zE^CCJn4sCV)sd78*7SSeO}Hxf)C|2Q%mSY1l{E_4lZ6*Ud3V5sAvv$t=<('
    'y)#FQ6k+4a!)MDw$@trF*yUoB>cZ4+;gLlk&2%MA9)C<6d<E{iRw>0GKc5o))*n&YLfjOhACXrB%{Tx<et;7}xZve}dc4t*2Gu=<'
    '#fuzK{Bzx5frli>%_TfmJ@H$h)U893*h}N#5R5xMB?Xsw|m{&|jCK-<nBynXK48mi)LFLv-CunnU>&GR1uzgU}Vl(tACF;nYipmb'
    'tG|CMfm$?Z`a%I9&0kd~`#`3GodBN64O?7_VlcVbfbzNEVTv7BwJqgSJThf>=bHg+|u(@6?MrQPvd18-D8Jl%=8QaFm{hjM8-'
    'CI<#%%m&;zber*Sw+r7tJrF=)%2Yaq1<E<&~vdr(dfF|)F(kf1kCHfaNN&+ORFX|t~{0|8WV}tF_Qkc+v(j&U+z*EhojK%1Yy)-'
    'Lsoe#Do)d<3TrS?m8yl+6zL`b8)ipTrAqw>R&IY-E--f#291z){C6jd7&CKPsur>u9^W^>dL`u-%-'
    'uc~1^dJCmlXNS<RDAa4I^W9bhtD{TW63h`>m$O;EH4i3X}TGo2pW>uu93KmP|}*{t5$IvujxfmlRdgBvo@Q$<!%q<C@M*qJeYaIz'
    '^&yL)K1CED1v70Hh90;SzQbMaa*Pnz6*x*9~O-o0Jk23y7?87*>^9H&-;Ns#H^~`IrgEF%8R;nMA1yPuI3x$z~30CmM5L-'
    '_cA*r(Z#V-*>Rq1N;_*B79H8o6Q_SAD99JwiHtv;m5+@qS+02y%of~-SwSjsmF~V<!4i}kV$`%3W7-'
    'm;>QcMKf8g;LQPg~Dsl)9OedPDEvScP@a(aY%(NA(-9eRN;+c|Vxt_-iCd)<2+2`5?OG1e1G}+w(<f%9u_3RrfG9MXRuqIM!%%>c'
    '&HI2BI&ESR}7+b0;OEw4F%auLTQxw%^l&_(hU}9*=Q>ousL+cn}ocH!m`|Tx>_K^eBkAiLk6Rt0pK><F)cLYV0F+uPQDF)KJzO=A'
    'Cr1ga7D&<_Q7p(0~sV*;|i`Hz*11sB=3~pmFE>|QbdrX4Is#rR6UCkwHq>Els>Nd@Hc$LaGDW>wBRK}JUfy<WSDw9MtLcudlSf%#'
    'ns6U~v;Eq-u@@T?)21fF2s#)@l(J;bljGPEW)nSqu^H*cnwsqAq9RwwMC__MCaxp4-'
    'wk5mNvo+V`>p>=>K*=8v>6gwrAxl=V<kCeridizDGOCdJtUyA^tPfzn2wHVr6&WS+m0@pwEf{>i99;n>!BYVYvX&PH9R+R=OX7WA'
    'nn(CAXH2FEOv%!xY^AyNL1H&uP#^Sy%eECtWNSgj2i_N%F(%2nO(fNIz*-'
    '@mDsk0hvY|N+Rg5)ee3le#%Tv#ILD>~*Ue&wZU=4Lw3-c<-'
    'bNorldaIR1K90E;T;?=I*tP^;ojA3PH_D+@Xhyn&)<sj}S5>x@yYaBc@4$Gy^60_#o$U>}v%RU^+u4TYa%)SaTdKUH!1}l$Z<(^W'
    '3^g)OjiS~-+OTj~Z}4tSCCo5Y$I@JfdIm}r*@of3-?qkO!;<S@;+?~vVuSEF053kO1YRX>^2(zwJc7{SD{5wt^?=+mY>mBs-'
    '1S?P%YU3m-G7kc?GWUB>+*kl{#^m;_!vE$*939{Q~IyYaFK-'
    '=g~$e~2l!3n=@`$8+frp%^;J!?tOeu*CM*!PVd;`aUEEh~Lt?gUNt97$Sr(^expc9jC^>7E<RXW<qUhx2^iEY>GYw@vvy5h`vZb4'
    '@q}VQ%RP<38N9G1FWDS*Dy32~#8$V9fub-`=-<6BoES4t_3VmJ&meo=`bPp?g%!Xlxp&n-'
    ')S+~_@c1E%)a;ib2u`Jz4st#No`~6PU4-'
    'l=|qBU2k!8UL3n(9%)2w`BvQLJau!20B_qN61zJGQ6ungI)pO7wS$AV+qKg|BymwmX7J2T?1N>RAxTHY~axVU*Wrs_HU1(b=-'
    'P1<plvz#;{nbh~e-^_b(Fk{t$T5fAG^F`VdC)bFx%ODQUi3={LCG-3ljRptNv^-'
    'n&ZM`bqCtz;l;;z&wJi+?LrUV*fe^Ipe4PlyeZoIvVGjWy80QY%*30=Gt{p6T3lij1E$o3-'
    '0ZONNEnrYJGMx~)=p>@d9(%1^xNczHz-f;xL)&<Wfpi7Fm%FlSiv^MeDcd%=f&l-'
    'wOoDzcn=w%L~9Y^&2m?8q9jJBUARu@2ZZajRek^x^2^lecTq@$tPADtE9q!TPI}g&mx*R+D8d$kAROvF0@6C?2>nNsRphyCxn8<U'
    '3UplfFQmlMuVA9JTvV<srCC6VP=U<Ve)85JxMudO>e0*pWL|BZOWj=3(2ghr?fEwUtrwWnSJJNz|hntl(58MolL8>2&TY^js+jM%'
    'vswsGyUM0lyz02<_SB??g8G_i1_UCkZRX)93%ws8BCwT1IIG3HMT*ou0vo>AI3C%pg-oxR<F(%t9oIrrQ=TwJGfREk0&K9*MC$z5'
    'M5jX->JJ^ATTd__U(O{VoqnM(fcheg=Pkw{rP&aD)GR<P{^4(&rU2=?0l4F~XgtTqSr$)@dmoTb+-'
    '`E|XSn`Jo>*{lcZ6&xFR`U#8SgX{V7L089sqF4{+Cdu$qZuai`OCEdl-QiDYjOvj?q=f4t0<$EyU6XWt@`1!AJ`lBy1-'
    'o(Wz41oN_^gB`YI!UmxU$bOS_f%V5ms6e@H-'
    'Utns=_KZfL~?&5&sV_{Cpg_;n_?xWXW&{Vrv~LF_RjSYbl<hI5HTp?%IOe^FxrPHG$VoZ`f(tJzd?U$nSVJ<5ekjq>q&~%bY)ol)'
    '1WM=!)bqS%<aOF<}%fB59ssskTQI#V(7l)o6<86k$l@=Y)-'
    'RiY*|=%BWJ~hFBSsNvCNF(dMU?ZPS6PJX7*Gf#G6?B7xH?OO^(+(6$`K<nkKBd-JCq<{!<g=Uo!jo0)fOi|73)sqsSYNI_VtPeG+'
    'u<m`B{QCp%T+vcLEEpZ$j77xcViKHr&Nv2Jhq!HKP;3>eG;;bpNe06+bnrTF%)6AMl2)tZO;qpVANz?o}JmsAlpw7d%wK%Ld{TEK'
    '%?($Wr+g&cLO{8HT6VBjQbX&1>#A6=X{jf1Zbc*(=kiNj-p^CgLUeNPf)%IY4j-'
    'iF9Vh6T{9(Q5o9n|4!32dWt^dL)A${hJEjQVG>pQLKZ;PGl>)QP+X&>8rv()Pf=X!5Q<oCJy;bqdCGo0ycCD;W_{I|Cx?EYt#)={'
    'OJ}92SX`i2Cn8o;WMdl8QidVZNKZnm<cqMV@~r9|q6%6Ll_qM+)N6$)zEdo-+}-Pbx#xSb9{`DQ60|U8-9uElB*sx)-yuJNc-'
    'Z4rZRREX6XYUJUw9Gvz>OjO=$kVR<gX$e*ln&wnTqL5E#wFDpYhjYEo2iUqSDH&T?OkUCMo7BJ}oT@6dIJ(*gH<fxoWD$!lZ*1$n'
    '^x#FpsXL64?YX+E25@`Cg(LO(KyVq~98w7V#g(}AUf-'
    'c7<rtP{+ax}D{C{ZNF9ZzzoM|I6sEZbN&`~C=f1Ph^YCG==JWq)6eJxY97n5{{{qi`A%&r!DuzPo}e;g5;PWZom3UwU@mpc<t&qo'
    'b-~wnml-7{3d201VCZF!rS?rlfj^uyqtJVJ#n*P3owQQ_4`LR^{^j=ih?m8UrSuB-qQe{K1&2^hXYTEP<dHlsB`EZ9Z>O#ytK|%s'
    '4E-'
    'z;g2M%*wq^vuaU7sa!qd_6Rj7C2_lq^~JhT$B*HI>RO3er<qvt#O`ybSVFIJV{;7pqA9XGe<{&);#j(iywNg4tqD~!xob$8Y;zr4'
    'SLT>@A%WwBdwX^vnLppGX*T59=|<Ky-TpS2S!v|*O1PbAPL%*HsQhjEvDaC`$k*$K{EUeR{wPF-q?dvgRGh3OyslG*S;4s3-'
    '(CJ3eBKW)-@p7P{DvP~{sO+(`*{m2)1!&@;Tqh5%YR5c?|hOirODu}V8Xbzg1v|P1aec83pdHljTpKx^U?{zg0%amO<sXlE{fr#-'
    '#%l*wB$g-B+SD~TC+RGokQc%>SCr}l}ROwiVQ_wv|qTc?z)z&N)E?&*)UM~kf@TyEHH?v&TYDG-'
    'I(7_Sc#s0AKxKSK94zmWx0WM5=8J$`NPd1yg9gpW)jO(=3{>i%VET1sw8uU9Q%$VF^4&lY%)t#Wz&T%`Q>6Y245f^Ucyub4Cm)dg'
    'BmNbe|MY(5VYA5?e_hQ57ij|E)_?C9X#@nH?|)fF6J+_WboKWEtTRG_PY$W^{kgR?fV#d4)d^xja*%e?vVK2RL!rkgJINcv80W(x'
    'l-Ty-aaNDkgM})YUch?6kSfmG3U$-'
    'g3Ooo7VoSBotVe^`~oH{LjL~(ckvv9?I^9h0NYb<`@KAn?AoPtxH<SCZpxM0w=1Z;D|P(yoCNyhB1|XOMpvbRzqthQwNs(oi#?yW'
    '-G!+?xz-+EbM>SIQvz$(N<r_BPw(x+O=e;)>AhhBlvGYY8{;EP?g-hV5#zncPl%Zzs-@t-'
    'r#M3=1o&XoC2SAXQ7L!QGqm)|&PqY=Cph>2kOcS>Dmjcu{W?{*6|_BBi|=U?5%^4`@#qvNt=(@;Vz~IrGV?u4`?DbOrXpBi5aQ<w'
    'ns$$&5orpLQ-XA8MT%jMg~OP&i>n(6xfqxR-%G5AC1Ev>`AK{0N|85^bGR@)@-BWlyP}EP2@&T+R-'
    '*J)mWI#$wjW1)IH%rvHo~(1xcuNmK{LQnDMpuac>i!VLaOE-B{p#*UN5}N6n+51&XleB!AFG<rh7J(Y?mNAg6vAnR*A$-'
    'YN(zI_Mq;(yjDJZtR)q~Q$j#VP~~Y8mp28l$JL0#n>#Kz*U&LLKCXkIDwCU2Ce(D5BKgJKWG=OsAv>yMbHe}=Ss{|GVYJG2P2FOO'
    'Wh?gD5CrqI3AL$(dx=VAli4f`22razfsB>)cq>~?*0Fh58G+X366rX}MZI!@ZTHZGNb=I~-'
    '4=5w!MZ(t<#JPa;M;uU4dBmpO)gpq@nCaj+Wu+>-o)JyH%G2yg~~-'
    '2GML*b8_3JWKx6opesuZI_{&ovnSygFx1cGx1<fR+To^Gq^{^kZ;Z<DHEx5q1m&$?>Teck2QwetqlB5WW3R%kEOAR>TWcd+`u|)~'
    'rE*_?w@6=i;Ke@`jBzhzTaVs49v0v2c_yDZX&z^rv&`oD~l2c1q&`hI+BsTKe_}4WEwBX!#+0ov{!OrQpS)B1MtTn95<HRL)ST%}'
    'Q9kdKTcgoC7bQKw~;0>*dll5K@g3(m(1_SsPNy47gLxhS9i?TESTJXmqvhMR4Z;qeGFod0C@RF9x4B2MTj+((R$GDbSwo`9lQUz*'
    'KQ(v7IE)L?0txiE&y+h$kk5CsZYWkC@M5`V=3kka3kHyw4Y@QM42qkM+Dfasp!xpRT!{9W6$}X02Pl`RxxSdW6rz3CzG8zj_KVDi'
    '%FFqE!rAxfiVF}#su+^-'
    'HykG83OEI^itr74yi88N8%aAvCH#);4cY=wDoMx86Cz_nEx;%~9kFLAATA|6?=*cDSTg|uIfzzrfmQ^!@Gox<=>^$_$hB;I(6#wE'
    '~(~JBk{ifGy4@zJuq%Ck7VZL?Yg#x33w};FYB<ItEIzlo#DXH=(cwc%v_aCFo2uz5|NwSeFM{TSO*+>EPV12pK73dVbCL6Uz-'
    ';Y@+X{0zbC26g)iOp4R<ryk|BuvOppMQT+>^RfERn}(rV!WL#bomt#RutBB!OiTam;a1g@w~z%Kiy9e=!Jr9Yf?)12pL3w^!)qtn'
    'sl@ocoKZgH8i`3S?;6DFR^YF@vbyS1%!WetE$rsvaeJhehdB*zI>VB+2RnUlU(d|N}3G95=95+J6UgV#PZMD!+x9zIAnAzWz2soD'
    'ls%#63qCKr~=MTF?ebI4lLu}Auj`V5RIu<^Cg>I7!o>RiilA_sk{l;PGek>%cVB!1hA18<M(ChS(jJ#{_R_Ty@9vNkFU@daQ%y<Y'
    'F<?Rwf#mjUQ1vnt4Y`h;^vi{x09<%Qs-'
    '5UIp&q!#lC0{3HH*9mXZWul9+Y<s@Lz9GZ)^38wo`@o+DmPldW}Ss;!j}k3ES6RWQNAxaXh4md*T{)An%{j)OYu$H8mw*1=VbqTy'
    '>HkL&2$jw5;fIO3tt2V=bVLcpYz*0Xe^GqA6CsdfA_%-'
    'xK?`jemqUes(?#BtSJL5J)KySRu2e;_zAfm0%h^?G`zv1^LjE_qi^Cu>;iM~?8s+?hrS=PewZv(0{|9^0*Tg@qHh<;6Qkg<|lm$I'
    'mfX3nqWBfOZ#rIv3fX`N)Q>ui`TxH+m@4auIeN)okkOng*Xfhfb0jmPAtcpNVgbLGEqe^SArT@!*t^_}*LLwyy6+jsDw?(R_V-'
    'r`R0b^5fxD%oG*P#=^?|7;Sbub~jdJidwsxBvT2=4s}V^B+Y!K-}l`+s_J=)XR5Hp=#Hd%sv<F_nG)4ySuwZ;pIbuZ--y$M3yy}}'
    '_uFo*!8$w|JwoP%K^?^erR`l+Kh=7>1rrdb8<hu-'
    '$5%WM^smA=2Q%efzuT%<)+FKHPfA8IT~jALDf7lY<U??!Mt0F;`)rBh(#SqB>DX`YDa*H(q#_|=@TJ5w+<dTe@ObCoQEl&V_wY}t'
    'e7tkCxA8XoaIo{{iFEv^pfe!uQo(z`1yjDj?<e*@$7;bYKa0ZtoZ5-'
    '(>2(xMEG=B6R~N3zs<y0lBIsg|C(GezOT!}6#5s|`Iq3xLpcT}6u;56r%#y+()dZ*cS;kXf>a2XNDL8vA(=3V%CaPYL10L+zXMzh'
    't5PANMu(-'
    'dMR=&;xNZcnK)>?w0!6_lNn`x>Asj5@+A<1Muc<XTY^v#Qddt0{s@c!XF`SpkP$)l~NbTGJ}1GCHIZDz*D2d%xP@@Bu|Jqk|tx8G'
    'G>e|WF;<PDof@0ihrM2_CtKGBcf+A+?b3?JP&qpB=5Ra2J2v+ECmsF&}tuvI~}h)IEcwZY@@9u)QPB*G+CsGJ9Xh+aqiLN!%Gl^v'
    'ophwDtW9K}#P-Bc)+0;-98Z-F-)Y}s>I8(~rEcP944NaBKIB`)TuTa+XD&xl(vl#N)-'
    'kdkU!z*TwvhGLeC*XafAVFQe$LZfz+d^o$E^1fd6z=}ajM(t<V#nXno47>PxWG`43#_S08vBkcTT66KL9$r+Y%~?VCj0}BgA&+a_'
    'z1Z^}#7^oNx0w?MQ9(!K@#)qiGZ8yuBKd55;ifbw3MjWe6?(d#VpbgyN1r3)=Tk7x-'
    '@E)5q|cbr$W$`imKmiR=7)mYl4?3^j7yS|9p6Rhc4A(oPik~*53YO@T|`Nd<#R#`CQ$d&+vWV^bcxQkzm^ev1|#(aj$?}Gn<ACWQ'
    '4NlejX}E`g#03*^6>{;V!d9?w1_U7ckS>_j$CK0H6i)3>FK!Ob!tNNC9reX@1pAY=%=DOr+*Y*MaU;kNvn%jB5=C_AHVteIQ~LM3'
    '`T!V`I~*b*HqE@=<b;!2XUw#_UjmKC~N#~#GNcbOp<GmMr1x|h$@!oT~kvKg0kd=OpqMor@T<BM%KsG!kAhR>4mgfxX@dgFcu}Lh'
    'L;v}2EUBH>Qk*YnA7xaSW~L~s2T?&cC@541U6!~@8D3?it>l;;{7+_{&N?WeCwVs-'
    'k;K9veWcHf?haVKnV7us#oDZB}J|zGO;&T5TF=@5_3Ms0nx#H)ie)WCt1S^3q`U$-'
    'IEN*@>G*suIm<H`Vhl(HK)Nex9|0Mnp53fMfv{$55eoKxhOkEv{h<%z7|FFznaw3T&IM-yQqY|kOcC*{faD4q|%;vof&n8+eFnAU'
    '6{A>3e<>ED<fMJH#x@3d|z~~+)j4#P|B5_nDa_cM(y8aw(6{~Aj4V_h?;@CpnI`reFBSli-'
    '$9$Go%_NXVNg*yoCM>lVg=>ofwLa{0Z}GqD<Rym~APNscS@nMbDF%Au~z$blKsQ>n>H+Tx9lZ!QY8u<WIq{AC)KTD=@EzesICVWm'
    'Lse)@-`z;uYw0!NjqsQPXwB)lADNXar)B%%@YCpDPXNq|tJDgOTYb!Kb>sRj}h9T>b?9{OZ4c|MG8^p#T+Qy%g3&&Lme-'
    '(FnPUW3)2r<SUZKqDGxksu7rS^Fh(FN<721Rmt-'
    '>l~mQTBxZ9|+L5^fPsX5*S58txHnLjm=wT$7a$|~}A;$@3n6#uqLdGvk*vLLjC6Rtmx%?-5f1x{{iycd-OPEu=na{uwHoO~@P^9o'
    'Y4Ta8!wyOrQZPSxX!_kn?3VzawE>W&hW*f4u6(Yx5#8WnA*dSB2v-'
    '8A#5Y=6fd&VFI$&oe=wvSIT`I51cOB@94mY)nX>N7`(i!23lKRn)lw70Q1kziq<>i9l9L4{oD!jDA`)_`_AfNf!b@m;V1r=hA>VI'
    '9G6Us{X1O6(6M7W)^4>zH68-'
    '0xp3ESEJ2G4I0EK+Q`<*Nht}Hi30jLoFs<QRM~hm*SeHXWO!*xvGP2q$}C7=SqsKTbgC7maMb26`TBKtW5K<gwY!bZIsI|p1&uGP'
    'K=piY$;cborD7FVb@)|C`gvwP~Z?gp5ivVB}8qJWaIZDD<?{2UKLU%WSXW#v8rZOwNi+MAJ?OJu*8NJ<`Du21bc4+OHUM^<3SK5c'
    '=V_i+gqI{uSbLCunZO3VcYNYM2JtDEpe^}cs2oAh#z4FQw6qOUD2+ltmfzE!?EOv&71v#h#m|+fA{%&FXiu>3@6;+SXWmgi{~QGS'
    '?{?lfs3Moz&X;*m*a`w4<aWxn_jI(O=34SDvuKOy>@ivpt0_dA$F_uItn+EMt7R_gRrJQ$vMH^QcsOrrGJ+o#&pT79CqX88SF?I3'
    '%;C3i8p+c4Ret)=2WMeN@5x5Iz46_zj7=^=od`>lx$o~WwCDtzAHIR<R3+D`g5#`E{2ggJl?5HyTg<AMoa`>FEB{@tYL%m{Uk@bS'
    'Qa7({f6IV?J6-0u-q&|FAA)lEU7QUg85%Ae<of2{PO27zqF`VDLxc=1JYABqem&rXt~PZf`IutpIeVRs-swTBH5}^(~&G&w<OOr8'
    '8;NyWrcW4P|))a0t-'
    'AUalQNmjMm=?I*Kpm)xE+T&JyjZdKD9+q^hS#RPSm9`tz<NnKJY3V9?+l{Ye!M^avZPMihMV|Cp&ozp9yu9aoYuVG~T^i(zFi=yw'
    '~u@=E0-@Z!p;$ni}8?XVNW1}!64Amv9uMJcs-'
    '6`*Dro<($~c#8b>uLBeGCi!H6I_(S1Bn#Y|;Z;jbRar3%ZT>4rEtPT$tW?LP=sX&xWK%*UmosKyZ91_EIFA!amaFYkG8G+LRZWrB'
    '+i-t0K7>M>We}Y%E9*H6!l>!@$|ocHZzgxjg~Go?i}y<rRQMt_wGw{+Y}2<*qG>B3#s`6ve_!x|Gj5aGu-'
    '}2rODaqs{B}Q^*Mz&ln=xC34knj4wUVImDz0Gz5m%w#Dw?4FNm30Z{zhVykMc3fv;l`@;?p-7fkXLnAx;nbpDxcAR#j!&ay-qGJX'
    'eR;Pt}QJsUDXMVwlAAOv9A5wRwt(AOyUJf=7m4Em%Gw9%%VtFt|bDGlghGSulL2=Wx@|Bo3B@q*_b}T7#pl>zZrHhDVsPw&7bse5'
    'Oq4Z!RHt=#DgxuON7MVVeZe>y*ltLJVtuoY-QHPPt-9M0OlWWx63T>Uxsq*_KI7&Z(=syjC)#FSBGwABxQ4w=hy`P3^O-'
    'G_^20#0a1njHvEgy*1=*_x;FOjGXJ>*>xZdH$y+}O%rtF)OqamishaPOfV5XNWvb|AQPq5VJ&1AV-'
    '4StSlfn8C2Dg%;1VSk?97UUrTgcwglQ#0BfHRr%5E5-'
    'J+Q?*J|nQ6>1VQHH^jxTi1X#V8(^jOvHC}VRcqk$U;r79){B=Hou)S(Lyfr55uHq{QKL)WR-'
    ')TTxtd0{OH%g{eG@DrFg+hsx2rqVjp}&mp0tu0<6yc8-'
    'jb5ww&c{KwvUo;w~~#t^4}=0Rp8#xAB$F6b}xE$+70cC%f+MvA0l3Yi0V4wuorVzitVmkZ6xk=X1wmcdk4<k-'
    'Z*frUFQvHaQcSZeZ77VzeVYT?xV*i+p>8U+HW4ZX1v?Hc<c2&$GUi{zoWkKN_2<Fg=`Eo;64?CjN(UJj=ntsjs)GIAfxr2{zQDS%'
    '~~uCD6Z;oUqd<zEE>CCm>VTAmVO7uwjebAPCho7-X41KQ2Zoqgz=i<znU@{#!oTAi)(k**f-'
    'TGRly2TCtmiFN)hIUyvv~5US|}KS_FF`bc~_H8l7UV+{UQAEBHGN*!OQFD~Pg5;N5Aux_~g-'
    'GE~DdbX`(pLzYzAP$WiVThcY#@W4J|%;x1ByPqf3*eSuMX-wHa1${X~CzgIQ18UX@QDmYj+WY~vnWu5vwI$f5zzEV+)F3lGur+0m'
    'xvH+)ie7F&XEW273R#1POckpXJaS`eIyS$cu)fQj6_9Hyl@Rc#%c4%uF07~fQ~(Y>dTACYMN(eZE-'
    'T3|I|^%jh7dI5g%Bp}_k@IRPCOceW@yJzZM52%;Nrs!Zq;FhahiT>xvcXw_6$rjvBGMLXo`Oy1E@2RG`R7wllUrGhKb~G$vVS7B2'
    '(`lup9y@2$R7S1g%diDRv{F68>nxQrr!|`Pbwd@$)r!;o$MADzz4b*@)sYM@Ec><xokL8Iw!{RuI$Vj>&DfL6I;U_@)@r{y2$o3s'
    'u&n+(2-~W(be-)dyEefst}`X3&ifQV`bMNNAFH4O&uX8Qd-GPwIo=2?^u=jA(MrGvGhNu~fr>L1d2Ma>^L7Y(+7cp_!_VWOBSwND'
    'l(v;UA_<@!uBjcHU;{x1&}POon0gDcah12X}};G-9ciMJ-h>HGuznb^xQEojjzdiR93uyqNf{biqD4Uf}z=tZ0HF0as-rajhXP6k'
    'HU2AP?a><h}ht3J$Am`ZkheMc{(X5NXXL(XuDkOJRSNTHf>#&(t9=Ds2qT3y$0`u*w(y{6%K;m@x}H696LBQnfV@Sp;4Rg@>!sl='
    '}+&L1B1-'
    'DesX>iB8{=k>pXe?S~h0GNdBTP{(ga3`4a{STL1h19<CJ<#^|$@@mHa%ru+&W+4i2%=5^K`NCVQ7s5EfCHFZS43DCr)2!TT;?I>H'
    '{=!|3#RrHpfAtEIb@2)Df#s+Rzbk?p*}O$Dti{gGQRTrw<>Y8%YiEXNGVC`pwOwNDGL4UrW6KEpUMvj{xi$^YS1BZ`s)|9$d^i}~'
    'M`7rSnGSjmRDpfpHJRkO4s%?h5XDdmdJf6?MUurCBXquWEP4s0g=4p!Jix+_BG@2ZUQ2$Gc$+(M7+}E<meACEK@XA^^Vj}eXlu?P'
    'w&?M0(f~r`(RiWoDGR2aO<?jB>fJs&_dER#uHUH74vP&FD7udX``I&LKmTE}Bz8s@<s;;iGYRmscXfp+gNfQ(Ux7(}H9dms4;RPQ'
    'dp_$f@hL~hhz^5)h;26_gPmni7(P-'
    'wz}re|u%W^PY+$WfVP2(#2L(%IpCNJYG`up|!u_u2cm0f2o$%kTsq87GjZ9z~lc(LkaDz5aR;twlk;{z4#4yt2g0xPWJiY!%&7h4'
    '`-vS`5DoRb0Z;*Q*5e~)z#&|=wWlJ?B)kU6og(Eo0MU^VqvzRJ-Hlr^WLyyd3*;iI$+24L}Z+{h@{Z*m`U490ypvw!xwGa3iLbhE'
    '#tFn+MC8ruSN>L35A=p>={#3@iQf^A8J9!1dwBB4$yNH_{9~`FDYinRb`l%@V`V^~3KD_)fth_%1C-J?@&n7GGS-'
    'Tn!Lgshje@O|y6Tm(Qv$rl-uj;T!3?~T8<;*o-jm-jfH|j0w8Zk_L?(AoV!cChhlH=IAq!N=#mZG?lt?Gv5%9aK%(AqNV(~;!7!h'
    'Da#!;zRFU25o|F9ZFfU~t0>YzoYmK)(v|s3Zl4#N-w+R7IsaRUO?>bw{SIU7~94i?N6+I&#*GBd4K;tEsEBWNc+j!P-'
    'eQ0X|P?8?pkjvy7}NrhHeikeM9?T`o;Yt`*N&Zfu@Z4i6^Y2GeK#TMEOXnx#OC@D_sQBcOOfD(SB-'
    'e<u!PReZuwy6`*gzCB|JC5M-'
    'qLD!4G2A+pG<3iKvP<(cY9&pk?nNfq4zw7WQYWI;mq~C?B4v<l{vi<t_#miliG_9*;*U^mUaul5LJlQQBr#EUutM~AVI#ut+!ydl'
    '_59yUh54P`YnwF_p#*Ruiz<b)%ba{J|Zo+G}Nr<^aN(JEd9q0uXQC$J|7++F`s$d4@ku`eD39yXuBwMJjfT|IKb2o&infqc{%3T$'
    'GspN9x-'
    'Yv=3BLLXAJx=q<B=!Nx*#|ZYqkhXPSCqR5_BP=O!o9^@9j4V{7p!~p5G_LCMWBj8h`Oi<RAZ`RP|79Sb3I8lxGtHdqriUcIaGFJ*'
    'y_zf35I7<!nX9G0M-'
    '9azy~dBsz57>Wm4_=NlZLu9XnX5IIDW*x4^RP22K#Pd@kbrjX^ZR%D6RGtNrP={HK<Je{XJzzh&{aDvs04k?h%x(a+>hO<~(3h{u'
    'nRl13;Q$9EkYNmnT*ZjhT?(O&^0qbc=5?)m3;!hQkHnl^JQj}t7&m3R@+w>jUaF8;UDSDH9?ccH`ZPB-shkqMD4g&OeJ`miV9!t!'
    '=;@JZ?+3;FEvWC;h=^u}YlczR>uJ48RKb)tiFVrk}lCJEKBZOv4uq!U{ON6<4R)9{F-'
    'IZV|(#h~0OP^Gfxw|Giq_FFMh;1Eh8q4ymT#`_&A8eM)OQg_8Ub=uHMoys@2W>Knvc{g7N8kQugF<7ps#T7}lDV0n`*CdT7E_BGV'
    'JX0&kQj}e-W~65e(Gn451*YJum}83D(buGn`3kns4`3+25Q3?g61CK6Qj?_e-'
    '%zVCMz@Kj={4R9?5@y+DTgI{nxy^H_hh;kc@l{^-'
    '3XV|ZA}83u<v^`{k?>~^1L)rV&f(O+nl{eDD*WIR!EXUc&UiZu0cA}$81!$pcitIemeW!Fh3MTFsusg*YJuxxI#5oSGjs{fA`5I+'
    'bHNxcHt{lHabD*M-{L#P(NYPH*pwVz-'
    '}zYBt2bv6nXbaFifv1M!$zQSgK67+739WiGE>a*va*oVr)aFa_v7YfogUF+)6Tq!=+Mz`-i88Vgalk9_&3h*m<o2-'
    '&LTG^Ffc9cB9ypR^oVnad}I6t-R%EV~JUq;otOYcEgZZPhw#hoE3b-'
    '#VvCbA#edqN)f8;iMVsrpOko(L<Vj9SUDeGfu_|hs$8RxF9WKt6O9(t;2IV5VeRa~x;?rE4dom-'
    '`bTN;(8pjTe=imH)=D9yHQBpLAcn~46;j5(*vU8~JJQ6v!qebv+>>Vfk69ljdyj&PkS5=&9zR+zF?vENA}SSau?$T!rd1oYTnr+)'
    '<jN7Y{YE!{o>ZN7-!2&*-'
    'Sis=crQ5H=|{d(@xq`38?Vj73{z|J!RdCpK^JWGQUM~Dp9Sw$_5$giKbK`yoS%Y&!0+{TAbI}vN*%J>|GmDs#mM8L5+nC!Dn4V+&'
    '#>vQEQt42mMf}6lQm_&!(-d7!HDBYswc~d2(@K^W9fpULo7vi9h;N`f-'
    'I>~RM&yghc8>2Y<G&gn@$z=74ptBZOOh73|V_#MRn0#1Min!fLQNr=9bba>A{KEs{S>ENS7gaO4U>{RYfS%5@R~q?K>^E8;NE|d?'
    'a{o)m6hql~zG&KDNsnHF#xH#>={)6|{B5eHWV`lxj<QhThqDBEkC5=HalmKRQ@{uw9T#e{_eea_>}IsWeDFO?BOds+A4f?YD6(<K'
    ')MPb(ouHlj$jb)MlNO?^8TLHvZgtK$S<}0aZ5JY*vUQBLN84*y57X=uIbe%aIzs;`O7EaO|uA3euWRn_Abe4#CP0!F%~bQ7QuOi6'
    'GYhn{m|$zQ><E|4TTCc3*Y@w3I4AtQoA<um(=JUFt}BtCR*Yh~7N^t_Y2ZxJs_58o>$R0}Q;p7R~Y!mGxWau!nsBJ^uU4zs5B0`|'
    '#s`zWi{Jm9EOlYU~>1f=t46BYtd+&~x}xusru2k~5>G*OgI=%L-'
    'yePQ**irL)l(vKmurdmI`2UC{~(coZygNN+Q~WTSEdMom1doS?A5l-n<*?x5d+9)-'
    'j4ZVYcxn+Lh_;@NN07VxxcyMNw?B@!3#^}q-B#0^IzMWYL+sf$?G&5#$B<Sy!_R7DGYD`Ft7kh#Ndy)}>w-'
    '8|O~qadUz)wHhMy8O}eZ(${hAVr+1yqk0>t-'
    'VVRAVj}@Q&~zOU`SMzrV?4RMX9m@{YQo`!?2M^!j(*y;ZFu<rlV=HO^fJixnoHfMB;oRYAc>zetG$&2>xeRH<W8qz^R5QV5V^VQ|'
    '>go!SOPYS;Uk@BLT97UbbG7N$tVb;eoWhak_D`bDD(i>jioD)0^aY@)Fxu3j1m`?sw5B@Ta?1lErhQ?J?vU$N@~jMX4&VIT^4y5i'
    '=$EMMF5ft}LlmF3Vs{p}^*Z_uVDoeGIYEDsOw^XEp~3X2_~yTC%R_nx%8gF$@kfxmZYTXYXDvo;DY}b9|ptL)X^?p~>MJjHzs4K^'
    'Kph>J2i{D6(pi`MFrvpf0Db4ZAf151M-'
    'lEFg*@DHMj(l1;@`t#U=!6S5hk&(+r9E)&&Sq4uoH2T9!=?v$l!eGc$Wb9FezZ7kXF1n$`Hx-'
    '%qXU8!B7Pk7554#>#G;Kogt3Ni4rsIu{3yzLuil`1+cTvbY~3?6@7K#2$oS}y#8+1=#BOU5N_;^tV)2=WH$^QjS3jS$12vP4~?NU'
    'E!wlI7}5Vg@Xwwhim6VH8PFU>c%A$ux5rnOflHFqcK*bClFqATC?w8QXqXn0Wb_SV?j^D&X&p*pA@dQOoPxAO;+jPR;p`Rkn4?s4'
    'Gi|kCs$f^&}>1rX(BixVbJ{)H4f}&t%cw!f-=ao-tFOUiAl=VzuPqJ{YiWFbMALFOMO0S+5`aLRM*>vF6#K*U0Aj?hfue?CkdRw~'
    'gZ`XN6qVkC3?Ry>U%YX7$bXrRlFL0QW2Khkttc{&>`Ud(3Jq%QuIqA{1#y38BQ&O=W>VnM!TSxTI;S1?IowNtWWdl4^k|W_qe^7|'
    't3sE0Xo&8A@5tM8PrmV}Ml)3oQl15_+8~SHSX7=0QP&lO9}6!5@nD>aCEW)liy)|3d-'
    '2{SNX!%$Lf{f;W>Jfb*EVX9AC4BF`CEtbVT~Ah#f$!ZPdREK|pb)OJYj-{w+MvQAakbX>O}&FI15<HH@q!owm1?-MT1xen)^9j-'
    '>a-i_?_swW(8pFW&y8*bdH2K^ZPJa{M_jy1gEV4bZ;5_&>+H&+X~#nxFo|6qH+^8bAK#rVHP(O+8g-'
    'Ojq4q#q~DZV7X2Qg(OwFT%uEX7?Sm-^WvIWY1GGDM6@;8ibpm{@bjcR`(YZ|JiX$(y**fe-)#r(~r_RAgPlS9T%+s-'
    '0zDFcV=quZ@l$j|4}9bliq)(Mwy*sFIFneN#gn9qp&$$A&IEfWUChOp0I)HnU4v|$a;tQ-'
    '8yQyo~yDfSqQ5ts&8;l+&dQ)PAAxGcW)!nW_tSWIpVp&mA5q5OqEj99}h#;kCBj~QhOLg9Tc?0N8&qh`P7TKcma@Wt<g<Zabrj77'
    '*RZI^V*>8l)+LSz}?oOzJb%e6;7so+-'
    'pzZ8^r+bAHuf!n@Mepa5TXaA>eEZY$pbo$*P{_GL5`M?6{a4@=FmF{bNSeFQ=c3p2)O*a@fbmy@DdfS3#`)Yp@hP5|xdASP00%RL'
    '>d!SzxVyd!iCCUZcj%HrtUT6V&FO%QRdYomgDbd)+>9rx}b1E+_Onq&jsX%Wl5HOWEqT<Ha#+6|)y377Yf*u)?`2VTn9aYTJ@UWK'
    '&X14qh5@RmXPLL9y}h(cWp^6ii=&fR71$Mx9?z#yKgzPuQlxI3MB2wJA8el|b%9MZS#SY?EN5xgK?vqezqfvToE`JlYzH@@6<ovd'
    'Kq@Br?5am12_O8~l0`fb>N_WRgf8P4{wYsPW(mqOLC{wI@~De8AfkvMhgBGFG_Fx(=VaPlK!B;>qN5?Lln~yvmQk+4d`5XBF-'
    '(WIpq~YjAIMSm-DE2h*zTDdEX@iB=4*YL;twoE9XC+{c!X`4YofR{l+%^dniR#MSVQU9~?4VcZPd;9Nqabc_prjh3+;UOt?@;ma>'
    'AY-'
    'r4U*s^f}FYoQ_hM0k#EGiBBJrkQLy>%toiXMwYKZvJ&`Hp`ck7)2oZFI@<O(KHPh=OiH@43)`CTKv9mM?`+0SVR=u$D)gLWxIql6'
    '0YR1bvwPQuBJ4&?=O-0)9WSi~8`4SSP!`FAL80`XLuJo)cdx=AE7>G!-Y)H*iXZz2N%(cbM2ll_NwIeLO-'
    'H<rl3?k0v7B>rt*x!v(`m4_+Y7;xYRoB?>t1m|Mr4GYuPLF1uRnrsZ4Jpalz`$TZyz?`++RH#+sl_cmL8aI(AkZj(HGYxu_Nvewx'
    '@?VcQJ=KZZmp(mZ~gEwUR@#Dt*=DzmiE$7`G<6+BaUYtCBQh)1VZ1Q)thZno;*Tai9&-S+tyjUWS*nw+5Zue~I(aF&}r&4dP-wCW'
    '>^UP}0`}e(}vjP9~Uh%qjnsq}j5Z>P3Io;R;FDqVv1QOL<;(QtCTob0$732YMy0zR|=_N|;Ng_P)^}!V!a2TfILR^Ay9#g2_sbq|'
    'I58ntx5P|XIfNRav@*xV=v3XdSyJ%y7bLUu^;Vq)MyqjqlOR8sKXN#nGus(V;Wa`Hk{iWF!Zkr-Dvm_V-doUYzC*wCwWr_yB1g|H'
    'IYEdbs_l46mv+%e+gO1FoFO`4N2doj4slhwg*gZ_oKd#cMoWW|FQ&{cW#8gc68;v1+v8cQB*S*#3^d+2SQ*;T)_?%+e*20;<!nmd'
    'wrfcdllbOeCLsPh=TDHP9DWOl$OkFQ5PPR}uB>%-yE!K5>r`45QzseM{20t76e1R@%xLjkZDsj_QB~>R}Vy3N0uA=Eo(-'
    'q64+RNoD!}A1U)4GC;%%ZST5{;0Q#8OZ6O)?opvx;aFO$RsYwuLdk0g`MFzy3i$^f8+k%fo)(1SyshAh4|_4|xxMk0TKtk|)m=`C'
    '<eW<|q`1vB4+<P{3Rfd}bZ66W)qh9}S#hYZB^HK1Es)Sc=}8<pG{f`6gf#Z1Jod?USG_`CRC4e3p49?0(qh(Yt-VPA7Qk{Y!x))7'
    'tSNkquJ4U_J1NVV2y+U+27y*KYXJ%YPON&gaj+KQVLNu!-'
    '+LmpgIQ6?y*g0M{G_ugS97QXBT^CU5r^1P@ywtlva0xB&cIxQ@?~I+WkS%=ko52Y!*E4s=M)95PiyTbmU(X!l!wQFHzB7g#TY1#n'
    'p|v8-dkRhv7u;;oNh@i=f=SJ5hp@WU#j6TzY&=HF}-;O^j#CYy?CnXc?8nn`8i>cpn1Zo7_SP*2tiDPVs-f>-'
    '@Wm?O!v{%8uC<bcnfGk!IquR*Z^n*YV+2bVvY$NQ$v`d5U0vnuZ9@tGxv!_qAMC#R3L9~@RFnVEK(7Dhj>jk6MqEuVA)Uc96dKRu'
    '0n7X_Sn&$-&1EBG-j)(N^vd?H0qv_f%-SXBE3myw5f*TC~~j#j%>#Rz;iI7^&t%z39*b|fTLL9R7oAj!XGm@3t*JB2kcLVo6V-'
    '6<&ylURnT=ml#;j(1LOSB}M9C+{|<d7ux>t%YYxg*1mjKlJ02Sw@U8p>n}M?%P5CSlsKSxpz;Cp;t_$LE{OCrpNqlT<`L;q@K|B8'
    '!4muAc$~V<XxZF)7(QbYbgUA6w+Q`IDJc4F;7KJ%F{}16hWA@2)8n5)tuOdSff%UCaDr#&4Mt?hF+6e_{sqfoHo3~zB8ecx}sbjQ'
    'DU${)O58*4ejo-xB>WxqlKbWCVwxO;grA#bako){AFdd(lWou9>$Uz*kQjYPW$=y!JYg;Lh${&=ihq%-'
    'k(&KQ8s}cnWA;L?0Gj!hxB?siW3fz*DBqhg50ek>nvwSYWp#lN>0tgl$Rap5Sqid*{QsOrKIf?Wpry#Z2Oh%omVTj_Ky@~*~tmVH'
    'rjy=zMWG|x_O&uE0*y_%}&2J3BqM8=A?#MM86!w@<}fD3hv0wAc+45-l;t5jdD~;P-<p}p6*O;&Akb(B-'
    'Zn*NMPGS8ii!{sey|DMs3Y;z1q-'
    '?Lh__>ajx~da_?N$dyNZaa7NGchW12n4T`O!4>#V~c$h7k5+2aF8xQe^d;8K>=yy1)%kJjAlNFHsnF8GLGc8wNn@_$^SJa|6e7%a'
    '=DGOp0<I_vP%Z`FD79L0?Tx_b0S9-'
    'V@0b3IEHMLcAOQVV|o0?V%j&u|aJ!qm8<yC}6$FmF(<Advg>s<co@^91XhDpO}N6Da8x=pq!rASIT9Q)w>W2#Y5biyyXt}BwF=~R'
    'NJu1U74$daz;s;(%OV(D6~UbJ{OYg2qE1nm)$^9SU_#a!-'
    'FQ6cc9aMYeY|BK2kjJ|EYnh(>Uhy*MJnJ+y$H2$HUKK7MFa=K3%7Q1l5i9AluKo!AdInTDdX(m)(b#Xdj{Myb&rl-Z-Op8#<w8|S'
    '}|A+yL4325xw;1y)7wi3cX6$dDzlUyjTCBEk^^W=j@Q(&?sGO`{;G*M|1T7y=;B<~Ymw|{X>Jr1d!9tgXU|uGUm))L;LG6yNxVQh'
    'OMF}S}_o(a!ZFj~{neIk5mss`z?fYQ>*5U+MsiB*c(wl%qq$7vd5<)XV^{NL;a1T}!e3<Brq?P|vt9g3OU|caQ*HjH=GgUPl+p=_'
    '9b!FEv2=fZ&n2rvQV7#_B4rcZHdO;8TRIF2k(IR9;^9goREgnqa%@E=bW)%y$I}y!N39TtIC3T9$@~T>pcqA2k;9x>Wc0X+7);TT'
    'Bp|9mVeB6d(iNNx`{kl5Iq+{fy+8D)nka1qE4JH>acS~)*lgq2uwvIwS01tOaYsBC+!=|zxD1&#c3rf$QL{3*}UPR}1R}cL2p6nK'
    '`CH?v3FD0>yOhc5%J<4N~M<>>yd^A~*|Ml-@Ny`8A^RMz@P6uTz85UWT&U$)fXqL<^fV_6o{~(~@)41>n%8|E%JV(-'
    'UGvw<O3&z5nDaP+-mCN@p|7A)~XhE1*h+-'
    '^(35RZic`R8OAWnHfSfMkJS#dd>iqC>+(b~!JGSC0?{!Zn1<MB@Aoso`Fj!;3m2)cX{*1V{@yxtDZL}WuRrFVAulgkf882z{SNPY'
    '#sz7O;8?<*NWN&@y3(UC)3l$xv~bf3fc^~Ul%S7Q8<%gPYWV0w3wZ<$L4$AWNed<{+$RjQ?d6xgWP(JZ(o|MvO!5axlgBP<{JxPs'
    'xMG5q7ZODG*IoytqeQxUTT8+FxjYWI%MwjZ}_2SZ+9Y8a+w77Q43cQZIouNcoKt%|T61Ev$vZYw%5kYm%egL6?7he7b=*@myC?$O'
    '`mEM8dlC`$HLiX_77jL`^*br`(1*-'
    'k#FDdfNHHV4~}x9z=Z{p2l0Q|l*h<KLTma{Y}x81j1k(OU=Xpnh*3%r`h>YV~4<TvjS3%e$8W31zY*%XgF>>+*K891Xy>iUk&d$c'
    'mg+N1yp_1K$M^Igc-'
    'n8CC8VobW#u)Hniy{L+%<r>hwiONJ>W>#CuD(@NoxFS4u&L)A*l4`bHN1#^;v)f6;9WD}PzFu(m}mOIYcsvW@MFs#Nwtsn8QrYb}'
    '?EyJp@0Rs#7E><@*cpVGI;R)!5qM9bvUqLhuckhr_I?X#omtX0e;s35bmRlPqN8%C;MOQWtPfiv%yJ$DSN7%)RqEP4QPxyW&GuVU'
    'Pt5)6cEM_sLaoyHcjWA2oiKlVbf)z_M9PfYZ41^t38xVmxs-4&6*M@bIymnTHv6WwI)-'
    '}yS$EIC7gY8*`1Bzn4#@cn~wRh{L_F6yc)a9zK*GUy#c)2Q**Lc^dgZ1LQ_HLiG!N{+(J`A|fpPECUUY{jUPeKkP6Kt@uH0lLi=;'
    'NKey^Y)kqvtl5M#$UkQl<M3A040M<By^#E7w%3A4cmbbZr;KJMCqnEs?AVrIH}z7ioZUz$Mh-'
    'Ms8PXl){NkgqtR$0vOc$mSA7A%4szzr2vT{=h9(ae<P11#uE{qVF`JJ81FUMi{j<qejVQb-HkaFJMI%3d7Q^;9IN?AjW%lpZD}SQ'
    'S)#INcW-'
    '0&aBrH3AVuw>Ka_W1b3MrH3*~FW9>Fp)A>2Sw9dT)293Ib;<kzc>nisEiE1tKs_u$~c+Z)$ayPe}7M#wo^b%sGdt&+;4=)omcU76'
    '{M$tYp)GBM7nX*rr@DV9ZCOD#~MlW7(%aGxaC{7H_ctD5cIsxvnMgLZ8ex>ps^={4D?HTphm(~>CrEvj9T2*Gb+bCp|nlYc7W?@S'
    '&c-'
    '=|fAgRt#|!(Pl?DYm<EwUODA6YJydyLaHs?TrK1+I5cKR9lZX_TJum*HO2Qy6V=3+UZO0bhh0$>hA`1vu7UfyJu&|Vg2IlmFNzU*'
    '9);v*9<TfVld;{zBgS!zN#U;5-'
    '$pa;T*EUFvedBZYE?M_~A4>F7Zs8LEH7a4Wa3#D$1z2y30M*Z^y+lTnZRDlCCL4QYmJ*EJc;zn4!purt9D*)G2s3g$cS5B!kc6cT'
    '<YXIq3l&wV568RmxCBfDA*knCcazn^@0Q5S@1U0XQq4!H|Dnu&zJN#KR^-pO(arTfVI-'
    ')_V1R#E+Q$dp4;G8Euo@$QMEhBc~64U&;P&ao)p$!Lc%BOSeo3xu_*sk%(C^$>6txxFQPT^CjIqJe7p=#E*4R8DEkiZ9G2jUw)2W'
    '<>l|k0STgF4TV{?^hps>=|{3LNFgwAI*~ie5=p9ZRUuVsjx4n#|8FT@3-+t|`3N@pLik)>Uc-'
    '1)ZYA48g}$0+L22}6Nt(v(tMJAwBtdy$k)kc;@r98h2TraSDf)(se2ChQf4Teu*Jk8s__uHUv{Kmw9{|?j2(u`+l7~Hc#I`s4Y~d'
    'Ky^h9S^tdICYz$Fg51E<1LGzptw&>cdToEBp0mK5QtMAO%`5a)mxh0qqW3AMSReOL<Q`0-'
    'G2#kbh#_3EdICM?z(ZQ+^i@{?cGE#b{7%J%fuGTr`dbxk?3$zVSJb1{_PNrK>lTkqKtop(*sEo((l)-'
    '_~}ChP9VRu+(|nlPDX5)RoadRjw3RoGwW+As8AkD{T|%&)SO4uCHQ4g&T-'
    'O*LWh`ZB%P>G+KfT88j_?I2!O@J?x|cWtJ0K^Er21Q{7QO>nMxh}z|Mz{!ABrQPu(B*cr#5B9(Q{TA5C{gD0Z=hIvK)kHh3<U@<8'
    'cCJr^AY^t>1?byXBG`ICI}X+bn9HnlKNB>Uf4uy3x^<ds{(=nx_v_gDf8f_{1iyCq;pH!%zjx(~jp9y!)n^v;V!t!TBUQl}Rb<3m'
    'f*&f`_!k^A6-'
    'zO7qLZ406*T?@uTfb(hu^#)ge5G&Cv832JFVZ_ukRJc*5Vz|EIOVO*&avId{@>jO<5w{(D7SHVC+|Mw}=*UCJ{2Og6;(|))N#nAk'
    ')_BRIM46Tb2L&<KO(-Pk;D-{rUg-%YXanPvDozt24OfQ3rFe%<^`?{-ginH#y>|Vc+c}**`3L=bpbLV~+_#7a3<neF(a-'
    '3keGK$;EYXb)oS)9NnX`hkq@A^3QZD1t7G+QtiSg5^;~x@7muAAaEvYk-Aw;;kD$AadGrI9+uFHP5kw^+3(n0=C=!SVhfd8cweN-'
    '&i4Lvou8<_jaVd&X!;XgR$9(rf7E927<bZTQInII0f8MmWKyo7n<K-'
    'itc48+Rh&9O)GTfOj&78f_08OWr0km>x=Pmf`fJ1SI}i3AKA1v4_rnXnEh@lWURy@1_Ttg{$*I%S$y*Z&|Jvn7J6orR$CXnahOCk'
    '*#*g*D!84#rRn@Ag&`FF}NklJIX>=O)VKrpZ9=meWkK64vnHWD6We-#F*LkL)8}dQ$%`i+EqSq!7v9-'
    '`GrHHuMD$41`R#{UT3@LxoQtAW+<P-'
    '+(!=17(b@tv#Uto!@?WRYU#@R$00=8ar!QN|h(==dy471#lcL#S0%Cq^$3q_i56O)qVOLVq28I%2!;`H@A_2d-'
    'XdGyXBy3<su3QECdm8-Dvq|QsGlvs%DF_v)7*g@FkYn-'
    '9UsZDX$QFp}*9XE8_gnw#FCxHlk%|Qzk4~cy>sDz;Hf)OUtS*b+ZXp1h%dV1J)?`L+LNju2{FI5N;w7XMs*U9>(<yF@ZEW?%+F%K'
    'KQI~uf6qP}n%^n=U4zWmAM&tW_G&gI7<K#ep-$uj-?f4=-oRN%jdXhS&ita59r`Bz_>-'
    '>cOVy;s7JOq6vQGCPb~5>*S@g};LD@k3Ef{sX~<MAeCjIJ!IBJWJBLo)mS8aqeIAyM=Mhs4@TE<rni9T=EfJu*mdfwj91-'
    'S*{)(yn20-VvFE_VKP;=48>FIuH7iu@&6(TVAg!%QC(LR?v=uR?W1p6*<xWk$a`%aJmuh-'
    'Ss|10srAVOT>j$uk1jt+g$w3X1*MCcD0p)Hi;QX0_8ZN36$TbCyJ-qtLn?{$VQqkQc`@oOxqU1SOAXX?1~OT33AG$WrLv=G@F<yP'
    '$)2Ow)OJ;`VBr&VpmHzd8BZn(2hgcTFRxFY<+~uN`87@2wp&%(Z^ZpBk0vqkv|fDtI>0begKDNp3I@2Ee!G1FhkTyR<j-q6DU}-'
    '2-'
    'H0mk3FD1nY8JIrg({`|`6F0xugJB?;Enh4`Z8so*)|eSJ3+|jJ}gVtlv?@bj@o=$GaW1|S8UzZ*jB6Kv8CQ_s3>!(ET+O>L>`9`H'
    'y#{FCx`d$?MMXwwdgszpM_@2$?3*%MNyJV@-'
    'eX#{gLZoQeS`^t#Gy#)$Yc3&XBUA_e%SYJM3RH`QR1j4v}A}H`;f|pApC6JnsBiy}|x$|8z$_ICahrp0qCZp6n<G7mbU<)BUr9?f'
    'oiVP~Upz^zDc8(cY%|XU;|T{DYQ#vD117{<z!Y<LCR^Z@1W!N6PEFXJ@bPHqKV?I4*cMapgx&M`FWANQaUhN~^o@!i06I%g@T#c<'
    '<nyD&WE!nFy^qg$y1LZCUN{N;G?3r?}<(I18fAY@S4?GS{h9YRh_>tu*{nlyrVuAmU&n`vQZZaPAW<&Jgy}wA~(1lmfjLgBa{zau'
    'szi8pFgvUHr7+YdRdUcRZ8^v>FYHC4Jt%{3%$pA5?Y@c8+)7MzHZO6DldBrxn7JG=mQJ9V7Srmp%S}f8S`Tz-'
    '?1MXg%r4ZtX&9HCfmS2GT9^YC-e+Zw1iu2f{-7xN<S-A}*_8&?Z$UWL`YYN|%@sGX2^TY}4xq;S^gv#xyuL$gcDC%KR_bLlQ-uSd'
    '@+B*_DixOuIe~4TFCjG>U4Hj$+a|UShSXXIASgh>6D$YWR%4JpTamVmwP0!q-'
    'Xd!Pen{w7qe<ak6tNiHJ+l$a{K|By2N@%ZjQP_!epvELH@?`P1FYiLHJUY6<<W>+>5eCcJhYiJt}U=Hk$4DhbbI1NQiPeeHmI_o5'
    'ke%ZNX0;|(SYL3%4x;)Zq8T8+RLYe1zYYqt~XLWi|8B0uAkl1TNBR3+<9&>I%pcwdJ*R*t}jV<C8D2;9o1T<s9v!)mrm$p-'
    'MG*IY}wBrBWyBiKWKI2Ot?rfBsAG#~8ft^!*T`UJw|dED3^$ZtL-#ygMCNxvV|NBX&hnss=m>oDlbS_&~*FyZ@AQT4Lq(-'
    '{%k^mbYGr_sUXFzhti6EzcBwo<9vgWa(jR%QoVfYvird8L{P-'
    '$puEp+7$!&_>M*f|w_?x@DZ3E#~qryU48&b}+81$h4j<%&9x+2kYXB+UVC6>a2vXjamDPW+n?G-n-'
    'G^5?|<O<K$%Ho%?xcP`*{@rnIa;Z=5fJx#6^uS><=fs|5Pj!$f-'
    '+Yd1=Xr`<o?dN?L2>DjqvC%@f*r0cJQ0Q~onra#HRKFvU{^V+UNT}ScFPcQ!$L7ei7%fDY2Lq9%C1&iw2QFdi=g7G*N^Rp0>E|_<'
    '|0RQ(X7E|T++DxN)an53M<#=;T<XqC4j~TsN+nJTRwH?XhuDre&_Vz6H$(@6Ia<9TYUHj{A?Yo@!Chb-mBYP68#L(&BS?tXU2&=C'
    '`R7aI93<FszSdW%W=8Eb#x?`vomn8$iFsi4>lI;*paxKOc)!`~t>_YbJkMXT}2Jh#W@aJFPmHi?K&wQRJ4*vM^+4H{?yk8#)Mrti'
    '%3<O;)WbO>0mp#F*GS)*`DkdAXhE<MfSTTyD^wlU7E);VKt)29tx02|8vR@T?)x=%q<x9BR;NVdq)CjAF+OQOHo+Pl3kLw#7TX*a'
    'J9h<tk$MjMX6C#(9@(28l@E|_HqCmj}`ent^r$#lBXO)ZO+ScLz&i32&hYt>R>-'
    'd3!RiUavC57smq?!tmn2wNKMIkV!6gVf>cJZ6lRjsZRq)vYL=y>Dw@Nv$si&P`|Qf>c&i{2zgok^&?9=uOJ6R^3nak_o@=0T-'
    'a**`qFzjb)L13%)C)1CdJ!^-'
    '`Q<L&gIP;bPa7iV~E&SEz>>n;h^iOqpYt`7@rj*usU&hju?NFq`&>2og#8$pa@+cE2nvmSFgVy&YL=+-'
    'S19;m#UsWZ=L9*nF!9<AyNiiLMX@GM?%1bY{-'
    '?5o>wqnyWz_ihILhzkvZTIo#`mdT%9{$>e)%?(%m?mnT$0!mRT8#R~JbgH<VIfiCC3Ue%r%C=3IZg~#z7<UV5I46{%m%kD9=-'
    '*C~$yalW%BHr4xpQ#1yYY5rnZs}<RrM-Wlqyk-'
    'Y&3R>axCg&!}iGh*(jW;X!wV?vTN$LMr7S{Jk6CAomrYEo1Vc6qIT}%YK(a3O%`@pzn$j}iNhAc%lb93Y%fE)CRByoe-'
    'f~(wbazC@-k|vNhfdA3qx>{Q};x>Ia-we6*i;aKmRVwhL0AM^Y`6O-'
    '0ucuwX$D0_VoSBf4KbZm2EK|eFNJ{6idFyyuI_<8wAlJjMO)v#T&p4m*Af-'
    'R4@3ks2BX!)nBj|V9EV|w0iAU|0y9}nQl?ZwKzn=m30+CT(dx`px8F@uKa$6tt0g9Ak7l5i!kGaVZv*0Em{au)hGh8RxDhas{dXm'
    'PI=-DY~6pbxA!KJ`qnD<-#$WZ=-mffXbZuC-MvHU-UImI@y5~NF<zB-'
    '1c>;5N+^LaE9C54E(Qj6Nm`~l(xxdMR@*r#WOH9XECs9l2bbSYD!(p&2CwXU&%cLccNOGby8NtyHiD@8|HGdwlBoe-'
    'l3w|^gI3TEFqwhGbZE{scqX8G_`0OYvUKov!FoTuIc8JFbZeRBpq2l$D)#%UR&d%2&MF%lTOzlI`R8TIO;PMhOFRA5aIEaSwOJ(#'
    'Iac_&O_r<WkPA|c`Zp(=e%&^@{dT(ohWw}^5q=eAZ0-<dKyW>_-'
    'p~(PQEM!mJTEYSu|V7*3MwreB~4_BC}$hh))53KYrxM5u?J^@t1|1)iOgRQUV)Zhi#iN$CJ=dWX<htUY~H*Hubkk^%)e}dVbp9f0'
    'nNwmT;1ObaD$`?a8va4`h9ul(ZQiK9VVNe#40gN`XBDdR}zo;nm6|E-|czfG$}XI=x+tT-'
    '4|E8A7CSPzp3q&q7M1GH}@erkNK+M{Ak8u-~Gn6_gBc|1%H2nRd-h}HgVkek7mCC5s1<a&H;#CEXRf_wJtxyk74e%E-'
    'R9uo9FPS1b#1P;g2Xb!u}-WFxm(&vfSoNi;q{cHyc6QrD_>#bN6s>8@#)#Y|W&R7gvP4fB5$9gYC-cV}S$_m4cN<-*-'
    'oXg3~3pHQrrRb<4Y}&K^<ZiiKWPKWvr87iDf#xqZ8WxGE_tJU-'
    'J}Iz>houID9Nz$SieGVyDt*ArwYcl*vnqlsunmC`CPR3tGQ?}K=0JxnfLQ*d+Rtq1#$_Wxw243?eyo&Ib<Fg<=90;7<}Q)tXmb7f'
    '<HH;-b@-G2OY$)wg-SUZ}$ZxTGnY)mH{V`6G7?gWv?!-DzXjnT&|s=2@s#TM%7GU}=JL|-wpOT-EJX?j*9`kOoqq$DCLVHHrZsuO'
    '-z+4DV~d%)RVq!q&HA?WT|zI@=?V|B2-'
    'vw@J3lfy@+_hEkR96#8C1N)Co9&91sXm%PbmQa&xtm|^tUE7RXt=e@#8al9f$Q!Bj>*#U$9UJU}<WyOx@Zsjp@y_l`^BYYnCemL^'
    'u1`^ubz#}74E$~kZ^`5V7*(Pp+CYP$86gdlYtu_d)z4*GhiTpMv+a%#%<{U8&a8n_ZcWY3E7KG3p+*91tnZz@ap0c6b*M%*tH*=*'
    '*wEDT-NyDq<&AUxX6GH9J-GKkd;7Heb}fu<dwyJN+>Sc6cVQmZnzuC=@-y+bbFr`Q4XqY?>)?q^-'
    'HY1Zo5xLe_n!auTL<mEH`{UT?Kj=FGqg7MP9G@;Pj=2~`%iY_efVYn$)k&dCoQ?Qza`5Dr;YQyPVelUH=TkZ(}Vr3qcP7G?4PP$R'
    'TTISCWyKwRN4q^gV1LzgIyxxtF4BBxmh)0_%?scaGTEmCPZ7ASE-'
    'Sdt0fE12J8)^J+8yMBTv4J2vE=tqRK|M!NTE7v+brO7D#zMZ2~N+sz~yoiT^Mzik}YUi-zlI=Cm&2%|av0N(8~Qj8a&F1hf*0S2Y'
    '6*+%BQjQ#sj4K$v1*no38{>At?&r2D4VAzvF=+3)_zR0&qAe*soSRE<Ofq()YpF;&lxn%M#z_@kDX(bao?h8ShqQZp6U>&n`)NS1'
    'y+$s%=Nc66!)3Dd;Do_}p`{=&nbB?ESIA}u`j*Px!f4Y#R^4E{t%`Js<;QF#f7E8rYSUr^!$_3EzU!-'
    '?`&9*0*%j0i@IM!3eL7!8k#s1Z^0G7J9x&gt=CetVkgQ(|)_zb$<vw%=|Gb*3yPf1c!;K{R3-'
    'M3;44v6<_dME6KRGV!z$^XEch;g8S1hg2Eqp1ZI@;PJizZ~qeNYF$nAaI0~@W4A+L+9lGVbw%@3RW>}=wmrdh-'
    '0MCmPylfFXm9Vq1VWQs5(WKs5}6s%F2Dg{g)Un{S0_Ika4c(#e6T_Mg8UIb9*NvzssTY(&k$_2aIMv?C1n_CY0+YOA7WuueR2Qlz'
    'dPRA|L?bVc8)R;4#D1nm&QTRZuv>kQQDJIm0LS|ryE(Sm^7L>S8_A%^lCcOP0NJU#Z*+yBZ{XH%X1yZh{>617^<Zc+c3Dr8I_k15'
    'k~NI{YDV7E5_2mHD!FEsIQbt0i{ny_j+lj8)7mi-&j<M_S(_i$an9M8;c_Se?{WyZv'
)

MAIN_GENRES = [
    "pop",
    "rock",
    "electronic",
    "jazz",
    "classical",
    "hip hop",
    "retro",
    "chill",
    "news",
    "folk",
]

EXTRA_STATIONS = [
    {
        "stationuuid": "extra-kz-retro-1",
        "name": "Retro FM Kazakhstan",
        "url": "https://retro.hostingradio.ru:8043/retro128.mp3",
        "favicon": "",
        "tags": "retro,pop,80s,90s",
        "country": "KAZAKHSTAN",
        "codec": "MP3",
        "bitrate": 128,
    },
    {
        "stationuuid": "extra-chill-1",
        "name": "Lounge & Chill Radio",
        "url": "https://stream.zeno.fm/0r0xa792kwzuv",
        "favicon": "",
        "tags": "chill,lounge,ambient",
        "country": "UNITED STATES",
        "codec": "MP3",
        "bitrate": 128,
    },
    {
        "stationuuid": "extra-jazz-1",
        "name": "Smooth Jazz Global",
        "url": "https://strm112.zeno.fm/0r0xa792kwzuv",
        "favicon": "",
        "tags": "jazz,smooth jazz,instrumental",
        "country": "GERMANY",
        "codec": "MP3",
        "bitrate": 128,
    },
]

COUNTRY_TO_ISO2 = {
    "kazakhstan": "KZ",
    "russia": "RU",
    "russian federation": "RU",
    "the russian federation": "RU",
    "united states": "US",
    "united states of america": "US",
    "usa": "US",
    "germany": "DE",
    "united kingdom": "GB",
    "uk": "GB",
    "france": "FR",
    "italy": "IT",
    "spain": "ES",
    "poland": "PL",
    "ukraine": "UA",
    "belarus": "BY",
    "turkey": "TR",
    "japan": "JP",
    "china": "CN",
    "south korea": "KR",
    "canada": "CA",
    "australia": "AU",
    "brazil": "BR",
    "india": "IN",
    "netherlands": "NL",
    "sweden": "SE",
    "norway": "NO",
    "finland": "FI",
    "switzerland": "CH",
    "austria": "AT",
    "czech republic": "CZ",
    "czechia": "CZ",
    "romania": "RO",
    "greece": "GR",
    "portugal": "PT",
    "belgium": "BE",
    "argentina": "AR",
    "mexico": "MX",
}


def is_android_env() -> bool:
    if os.environ.get("ANDROID_ROOT") or os.environ.get("ANDROID_DATA"):
        return True
    if Path("/storage/emulated/0").exists():
        return True
    return False


def station_host_port(station: dict | None) -> tuple[str, int] | None:
    """Host/port of a station stream URL (used as one more reachability probe)."""
    try:
        parsed = urllib.parse.urlparse(str((station or {}).get("url") or "").strip())
        if not parsed.hostname:
            return None
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return parsed.hostname, int(port)
    except Exception:
        return None


def has_internet_connection(extra_target: tuple[str, int] | None = None, timeout: float = 2.0) -> bool:
    """Fast "is the internet reachable?" test; never raises.

    Several well-known endpoints (and the station's own server, if given) are
    probed in parallel; the first one that answers means "online". Airplane
    mode fails instantly, a Wi-Fi without internet fails after `timeout`.
    """
    targets = [("1.1.1.1", 443), ("8.8.8.8", 53), ("77.88.8.8", 53)]
    if extra_target:
        targets.append(extra_target)

    def _probe(target) -> bool:
        try:
            with socket.create_connection(target, timeout=timeout):
                return True
        except Exception:
            return False

    pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(targets))
    try:
        futures = [pool.submit(_probe, target) for target in targets]
        for future in concurrent.futures.as_completed(futures, timeout=timeout + 1.0):
            if future.result():
                return True
    except Exception:
        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return False


def fix_broken_event_annotations(service_cls) -> None:
    """Make Flet able to resolve the event fields of the native extension.

    Flet needs `on_xxx: Optional[EventHandler[SomeEvent]]` to build the event
    object. If an extension declares such a field without the event type
    (e.g. a bare `Callable`), Flet raises
    "[resolve error] on_media_command: tuple index out of range" the moment the
    native side fires the event (for example when the stream cannot be played
    because there is no internet) and the whole app stops working.
    Such fields are re-declared here as plain `ControlEvent` handlers.
    """
    from typing import ForwardRef, Optional, get_args

    fixed = Optional[ft.EventHandler[ft.ControlEvent]]

    def _is_broken(annotation) -> bool:
        if isinstance(annotation, ForwardRef):
            return False  # Flet evaluates these itself
        try:
            clbs = get_args(annotation)
            clb = clbs[1] if len(clbs) > 2 else clbs[0]
            get_args(clb)[0][0]
            return False
        except Exception:
            return True

    for cls in getattr(service_cls, "__mro__", ()):
        if str(getattr(cls, "__module__", "")).split(".")[0] in ("flet", "flet_audio", "builtins"):
            continue
        annotations = getattr(cls, "__annotations__", None)
        if not isinstance(annotations, dict):
            continue
        for name, annotation in list(annotations.items()):
            if name.startswith("on_") and _is_broken(annotation):
                annotations[name] = fixed
                print(f"Fixed event annotation: {cls.__name__}.{name}", flush=True)


def get_recordings_dir() -> Path:
    """Return a writable app-private directory on Android, public project dir elsewhere.

    Android's scoped-storage rules do not allow ordinary file writes to an
    arbitrary folder under Download. Keep active recordings in the app's
    private files area instead of silently selecting a public path that the
    MediaProvider may later reject.
    """
    if is_android_env():
        storage_root = Path(os.environ.get("FLET_APP_STORAGE_DATA") or str(Path.home()))
        private_dir = storage_root / "RADIO-WORLD-FREE" / "recordings"
        private_dir.mkdir(parents=True, exist_ok=True)
        return private_dir

    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    return RECORDINGS_DIR


def get_next_recording_path(rec_dir: Path) -> Path:
    rec_dir.mkdir(parents=True, exist_ok=True)
    max_num = 0
    for item in rec_dir.iterdir():
        if item.is_file() and item.suffix.lower() == ".mp3":
            stem = item.stem
            if stem.isdigit():
                val = int(stem)
                if val > max_num:
                    max_num = val
    return rec_dir / f"{max_num + 1:05d}.mp3"


def normalize_country_name(country_name: str) -> str:
    raw = (country_name or "").strip()
    if not raw:
        return "UNKNOWN"
    lower = raw.lower()
    if lower in ("russia", "russian federation", "the russian federation"):
        return "RUSSIA"
    return raw.upper()


def iso2_to_flag(code: str) -> str:
    clean = (code or "").strip().upper()
    if len(clean) == 2 and clean.isalpha():
        return "".join(chr(0x1F1E6 + ord(ch) - ord("A")) for ch in clean)
    return ""


def country_to_flag(country_name: str) -> str:
    name = (country_name or "").strip()
    if not name:
        return ""
    if len(name) == 2 and name.isalpha():
        return iso2_to_flag(name)
    iso2 = COUNTRY_TO_ISO2.get(name.lower())
    if iso2:
        return iso2_to_flag(iso2)
    return ""


_EMBEDDED_LOGO_MAP: dict[str, str] | None = None


def get_embedded_logo_map() -> dict[str, str]:
    """Read station logos from the bundled M3U once; no external catalog is used."""
    global _EMBEDDED_LOGO_MAP
    if _EMBEDDED_LOGO_MAP is not None:
        return _EMBEDDED_LOGO_MAP
    result: dict[str, str] = {}
    try:
        embedded_m3u = zlib.decompress(
            base64.b85decode(EMBEDDED_DEFAULT_PLAYLIST_B85.encode("ascii"))
        ).decode("utf-8-sig")
        parsed = parse_playlist_text("Русские радиостанции", embedded_m3u)
        for station in parsed.get("stations", []):
            url = str(station.get("url") or "").strip()
            logo = str(station.get("favicon") or "").strip()
            if url and logo:
                result[url] = logo
    except Exception as exc:
        print(f"Embedded station logo index failed: {exc}", flush=True)
    _EMBEDDED_LOGO_MAP = result
    return result


def _is_supported_logo_image(data: bytes) -> bool:
    """Accept only raster formats supported by Flutter; reject HTML/ICO/SVG."""
    if not data:
        return False
    return (
        data.startswith(b"\x89PNG\r\n\x1a\n")
        or data.startswith(b"\xff\xd8\xff")
        or data.startswith((b"GIF87a", b"GIF89a"))
        or (len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


_LOGO_DOWNLOAD_SEMAPHORE = threading.Semaphore(6)


def load_station_logo_base64(url: str) -> str:
    """Download a station logo once and keep it in the app's persistent cache."""
    clean_url = str(url or "").strip()
    if not clean_url.startswith(("https://", "http://")):
        return ""
    try:
        cache_dir = DATA_DIR / "station_logos"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file = cache_dir / (hashlib.sha256(clean_url.encode("utf-8")).hexdigest() + ".img")
        if cache_file.exists():
            cached = cache_file.read_bytes()
            if _is_supported_logo_image(cached):
                return base64.b64encode(cached).decode("ascii")
            try:
                cache_file.unlink()
            except Exception:
                pass

        with _LOGO_DOWNLOAD_SEMAPHORE:
            response = requests.get(
                clean_url,
                timeout=(4, 8),
                headers={"User-Agent": "RADIO-WORLD-FREE/1.0"},
                stream=True,
            )
            response.raise_for_status()
            chunks = []
            total = 0
            for chunk in response.iter_content(16 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > 2 * 1024 * 1024:
                    return ""
                chunks.append(chunk)
            image_data = b"".join(chunks)
        if not _is_supported_logo_image(image_data):
            return ""
        cache_file.write_bytes(image_data)
        return base64.b64encode(image_data).decode("ascii")
    except Exception as exc:
        print(f"Station logo download failed: {clean_url}: {exc}", flush=True)
        return ""


def ensure_dirs():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    get_recordings_dir()
    if not FAVORITES_FILE.exists():
        FAVORITES_FILE.write_text("[]", encoding="utf-8")
    if not PLAYLIST_FILE.exists():
        PLAYLIST_FILE.write_text("[]", encoding="utf-8")
    # Initialize on first launch. Also migrate the untouched three-station
    # placeholder created by older versions, but never replace user-edited data.
    should_seed_embedded = not CUSTOM_PLAYLISTS_FILE.exists()
    if CUSTOM_PLAYLISTS_FILE.exists():
        try:
            existing_playlists = json.loads(CUSTOM_PLAYLISTS_FILE.read_text(encoding="utf-8"))
            if (
                isinstance(existing_playlists, list)
                and len(existing_playlists) == 1
                and isinstance(existing_playlists[0], dict)
                and existing_playlists[0].get("id") == "pl-default-1"
                and existing_playlists[0].get("name") == "My Radio"
            ):
                old_stations = existing_playlists[0].get("stations") or []
                old_urls = {st.get("url") for st in old_stations if isinstance(st, dict)}
                extra_urls = {st.get("url") for st in EXTRA_STATIONS}
                should_seed_embedded = old_urls == extra_urls
        except Exception:
            # Preserve a damaged or user-managed file rather than silently
            # replacing it; the normal loader can report/handle it separately.
            should_seed_embedded = False

    if should_seed_embedded:
        try:
            embedded_m3u = zlib.decompress(
                base64.b85decode(EMBEDDED_DEFAULT_PLAYLIST_B85.encode("ascii"))
            ).decode("utf-8-sig")
            default_playlist = parse_playlist_text("Русские радиостанции", embedded_m3u)
            default_playlist["id"] = "pl-embedded-russian-default"
            default_playlists = [default_playlist]
            if not default_playlist.get("stations"):
                raise ValueError("The built-in playlist has no stations")
        except Exception as exc:
            print(f"Embedded playlist initialization failed: {exc}", flush=True)
            default_playlists = [
                {
                    "id": "pl-default-1",
                    "name": "My Radio",
                    "stations": filter_https_stations(EXTRA_STATIONS),
                }
            ]
        CUSTOM_PLAYLISTS_FILE.write_text(
            json.dumps(default_playlists, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    # Older installs already have the 2,216-station playlist saved without
    # favicon fields. Enrich matching entries from the same embedded M3U,
    # preserving all user edits and station ordering.
    try:
        logo_map = get_embedded_logo_map()
        if logo_map and CUSTOM_PLAYLISTS_FILE.exists():
            saved_playlists = json.loads(CUSTOM_PLAYLISTS_FILE.read_text(encoding="utf-8"))
            changed = False
            if isinstance(saved_playlists, list):
                for saved_playlist in saved_playlists:
                    if not isinstance(saved_playlist, dict):
                        continue
                    for station in saved_playlist.get("stations") or []:
                        if not isinstance(station, dict) or station.get("favicon"):
                            continue
                        logo = logo_map.get(str(station.get("url") or "").strip())
                        if logo:
                            station["favicon"] = logo
                            changed = True
            if changed:
                CUSTOM_PLAYLISTS_FILE.write_text(
                    json.dumps(saved_playlists, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
                print("Station logos added to the saved playlist", flush=True)

        # Favorites are stored as independent station records, so enrich them too.
        if logo_map and FAVORITES_FILE.exists():
            saved_favorites = json.loads(FAVORITES_FILE.read_text(encoding="utf-8"))
            favorites_changed = False
            if isinstance(saved_favorites, list):
                for station in saved_favorites:
                    if not isinstance(station, dict) or station.get("favicon"):
                        continue
                    logo = logo_map.get(str(station.get("url") or "").strip())
                    if logo:
                        station["favicon"] = logo
                        favorites_changed = True
            if favorites_changed:
                FAVORITES_FILE.write_text(
                    json.dumps(saved_favorites, ensure_ascii=False, indent=2),
                    encoding="utf-8",
                )
    except Exception as exc:
        print(f"Station logo migration skipped: {exc}", flush=True)


def load_favorites() -> list[dict]:
    ensure_dirs()
    try:
        data = json.loads(FAVORITES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_favorites(items: list[dict]):
    ensure_dirs()
    FAVORITES_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_playlist() -> list[dict]:
    ensure_dirs()
    try:
        data = json.loads(PLAYLIST_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_playlist(items: list[dict]):
    ensure_dirs()
    PLAYLIST_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_custom_playlists() -> list[dict]:
    ensure_dirs()
    try:
        data = json.loads(CUSTOM_PLAYLISTS_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return []
        cleaned: list[dict] = []
        for idx, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            pl_name = str(item.get("name") or f"Playlist {idx + 1}").strip()
            pl_id = str(item.get("id") or f"pl-{idx + 1}").strip()
            raw_stations = item.get("stations")
            st_list = filter_https_stations(raw_stations) if isinstance(raw_stations, list) else []
            cleaned.append({"id": pl_id, "name": pl_name, "stations": st_list})
        return cleaned
    except Exception:
        return []


def save_custom_playlists(items: list[dict]):
    ensure_dirs()
    CUSTOM_PLAYLISTS_FILE.write_text(
        json.dumps(items, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def decode_playlist_bytes(raw_bytes: bytes) -> str:
    """Decode playlist bytes using common encodings."""
    for enc in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            return raw_bytes.decode(enc)
        except Exception:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def read_local_playlist_file(file_path: str) -> tuple[str, str]:
    """Read a local M3U/text playlist file safely across common encodings."""
    p = Path(file_path)
    if not p.exists() or not p.is_file():
        raise FileNotFoundError(f"File not found: {file_path}")
    raw_bytes = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1251", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            return p.stem, text
        except Exception:
            continue
    return p.stem, raw_bytes.decode("utf-8", errors="replace")


def parse_playlist_text(playlist_name: str, raw_text: str) -> dict:
    """Parse M3U, 'Name | URL', 'Name, URL', or raw HTTPS URLs into a playlist object."""
    clean_name = (playlist_name or "").strip() or "New Playlist"
    lines = [ln.strip() for ln in (raw_text or "").splitlines() if ln.strip()]
    stations: list[dict] = []
    seen_urls: set[str] = set()
    pending_title: str | None = None
    pending_logo: str = ""

    for idx, line in enumerate(lines):
        if line.upper().startswith("#EXTM3U"):
            continue
        if line.upper().startswith("#EXTINF:"):
            comma_pos = line.rfind(",")
            if comma_pos != -1:
                pending_title = line[comma_pos + 1 :].strip() or None
            # Standard IPTV/M3U logo attribute: tvg-logo="https://.../logo.png"
            logo_match = re.search(
                r'\btvg-logo\s*=\s*["\']([^"\']+)["\']',
                line,
                flags=re.IGNORECASE,
            )
            pending_logo = logo_match.group(1).strip() if logo_match else ""
            continue
        if line.startswith("#"):
            continue

        station_title = ""
        station_url = ""

        for sep in (" | ", "|", " - ", ","):
            if sep in line:
                left, right = line.split(sep, 1)
                right_clean = right.strip()
                left_clean = left.strip()
                if is_stream_url(right_clean):
                    station_title = left_clean
                    station_url = right_clean
                    break
                if is_stream_url(left_clean):
                    station_url = left_clean
                    station_title = right_clean
                    break

        if not station_url and is_stream_url(line):
            station_url = line

        if not station_url or not is_stream_url(station_url):
            pending_title = None
            pending_logo = ""
            continue

        if station_url in seen_urls:
            pending_title = None
            pending_logo = ""
            continue
        seen_urls.add(station_url)

        if not station_title:
            station_title = pending_title or f"Station {len(stations) + 1} ({clean_name})"
        pending_title = None

        stations.append(
            {
                "stationuuid": f"pl-{clean_name}-{idx}-{len(stations)}",
                "name": station_title,
                "url": station_url,
                "favicon": pending_logo,
                "tags": clean_name.lower(),
                "country": clean_name.upper(),
                "codec": "HTTPS",
                "bitrate": 0,
            }
        )

    return {
        "id": f"pl-{int(time.time() * 1000)}-{random.randint(100, 999)}",
        "name": clean_name,
        "stations": stations,
    }


def is_stream_url(url: str) -> bool:
    """Accept both secure and ordinary HTTP radio streams from M3U playlists."""
    clean = (url or "").strip().lower()
    return clean.startswith(("https://", "http://"))


def filter_https_stations(stations: list[dict]) -> list[dict]:
    return [st for st in stations if is_stream_url(st.get("url") or "")]


def merge_stations_unique(primary: list[dict], extra: list[dict]) -> list[dict]:
    merged: list[dict] = []
    seen_keys: set[str] = set()
    for st in list(primary) + list(extra):
        key = (st.get("stationuuid") or st.get("url") or "").strip()
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        merged.append(st)
    return merged


def _convert_onlineradios_station(st: dict) -> dict | None:
    if not isinstance(st, dict):
        return None
    stream_url = (
        st.get("stream_url")
        or st.get("streamUrl")
        or st.get("url_resolved")
        or st.get("url")
        or st.get("stream")
        or ""
    ).strip()
    name = (st.get("name") or st.get("title") or "").strip()
    if not name or not is_stream_url(stream_url):
        return None

    raw_tags = st.get("tags") or st.get("genres") or st.get("genre") or ""
    if isinstance(raw_tags, list):
        tags_str = ",".join(str(x).strip() for x in raw_tags if str(x).strip()).lower()
    else:
        tags_str = str(raw_tags).strip().lower()

    raw_country = st.get("country") or st.get("country_name") or st.get("countryName") or ""
    if isinstance(raw_country, dict):
        raw_country = raw_country.get("name") or raw_country.get("code") or ""

    raw_id = st.get("id") or st.get("uuid") or st.get("stationuuid") or stream_url
    bitrate_val = st.get("bitrate") or 0
    try:
        bitrate_int = int(bitrate_val)
    except Exception:
        bitrate_int = 0

    return {
        "stationuuid": f"or-{raw_id}",
        "name": name,
        "url": stream_url,
        "favicon": "",
        "tags": tags_str,
        "country": normalize_country_name(str(raw_country)),
        "codec": str(st.get("codec") or st.get("format") or "").strip().upper(),
        "bitrate": bitrate_int,
    }


def fetch_onlineradios_catalog(country_code: str = "", limit: int = 20000, on_progress=None) -> list[dict]:
    """Fetch stations from OnlineRadios.app (HTTPS streams only)."""
    headers = {
        "User-Agent": "RADIO-WORLD-FREE/1.0 (RADIO-WORLD-FREE)",
        "Accept": "application/json",
    }
    candidate_endpoints = [
        "https://onlineradios.app/api/v1/stations",
        "https://api.onlineradios.app/v1/stations",
        "https://onlineradios.app/api/stations",
    ]

    stations: list[dict] = []
    seen: set[str] = set()
    page_size = 500
    page_num = 1
    active_endpoint: str | None = None
    last_errors: list[str] = []

    while len(stations) < limit:
        current_limit = min(page_size, limit - len(stations))
        params = {}
        if page_num == 1 and not country_code:
            params["limit"] = current_limit
        elif country_code:
            params["country"] = country_code.upper()

        payload = None
        endpoints_to_try = [active_endpoint] if active_endpoint else candidate_endpoints
        for endpoint in endpoints_to_try:
            try:
                response = requests.get(
                    endpoint,
                    params=params,
                    headers=headers,
                    timeout=(6, 15),
                )
                response.raise_for_status()
                data = response.json()
                if isinstance(data, list):
                    payload = data
                elif isinstance(data, dict):
                    for key in ("stations", "data", "items", "results"):
                        if isinstance(data.get(key), list):
                            payload = data[key]
                            break
                if payload is not None:
                    active_endpoint = endpoint
                    break
                last_errors.append(f"{endpoint}: unexpected JSON structure")
            except Exception as exc:
                last_errors.append(f"{endpoint}: {type(exc).__name__}: {exc}")

        if payload is None:
            if not stations:
                raise RuntimeError("OnlineRadios.app is unavailable: " + " | ".join(last_errors[-3:]))
            break

        if not payload:
            break

        added = 0
        for item in payload:
            station = _convert_onlineradios_station(item)
            if not station:
                continue
            key = station["stationuuid"]
            if key in seen:
                continue
            seen.add(key)
            stations.append(station)
            added += 1

        if on_progress:
            on_progress(len(stations), "OnlineRadios.app")

        break

    if not stations:
        raise RuntimeError("OnlineRadios.app returned no HTTPS stations")
    return stations


def _radio_browser_api_hosts() -> list[str]:
    """Discover Radio Browser mirrors using DNS, with API-based fallback."""
    hosts: list[str] = []
    seen: set[str] = set()

    def add_host(value: str):
        host = (value or "").strip().rstrip(".").lower()
        if host and host.endswith(".api.radio-browser.info") and host not in seen:
            seen.add(host)
            hosts.append(host)

    # Official discovery method: resolve all.api.radio-browser.info and reverse-resolve IPs.
    try:
        for item in socket.getaddrinfo("all.api.radio-browser.info", 443, type=socket.SOCK_STREAM):
            ip = item[4][0]
            try:
                add_host(socket.gethostbyaddr(ip)[0])
            except Exception:
                continue
    except Exception:
        pass

    # Alternative official discovery method: DNS SRV record.
    try:
        import dns.resolver  # optional dependency; DNS A/AAAA discovery above still works without it
        for answer in dns.resolver.resolve("_api._tcp.radio-browser.info", "SRV", lifetime=3):
            add_host(str(answer.target))
    except Exception:
        pass

    # Known mirrors are fallback candidates, not the only candidates.
    for host in ("de1.api.radio-browser.info", "nl1.api.radio-browser.info"):
        add_host(host)

    random.shuffle(hosts)

    # Ask reachable mirrors for their current mirror list; this also helps when
    # reverse DNS is blocked by the user's network.
    discovered = []
    for host in list(hosts):
        try:
            response = requests.get(
                f"https://{host}/json/servers",
                headers={"User-Agent": "RADIO-WORLD-FREE/1.0"},
                timeout=8,
            )
            response.raise_for_status()
            data = response.json()
            if isinstance(data, list):
                discovered.extend(item.get("name", "") for item in data if isinstance(item, dict))
        except Exception:
            continue
    for host in discovered:
        add_host(host)

    random.shuffle(hosts)
    return hosts


def _convert_station(st: dict) -> dict | None:
    stream_url = (st.get("url_resolved") or st.get("url") or "").strip()
    name = (st.get("name") or "").strip()
    if not name or not is_stream_url(stream_url):
        return None
    return {
        "stationuuid": st.get("stationuuid") or stream_url,
        "name": name,
        "url": stream_url,
        "favicon": "",
        "tags": (st.get("tags") or "").strip().lower(),
        "country": normalize_country_name(st.get("country") or ""),
        "countrycode": str(st.get("countrycode") or "").strip().upper(),
        "codec": (st.get("codec") or "").strip(),
        "bitrate": st.get("bitrate") or 0,
    }


def load_catalog_cache() -> list[dict]:
    try:
        data = json.loads(CATALOG_CACHE_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return filter_https_stations(data)
        return []
    except Exception:
        return []


def save_catalog_cache(stations: list[dict]):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = CATALOG_CACHE_FILE.with_suffix(".tmp")
        temp_path.write_text(json.dumps(stations, ensure_ascii=False), encoding="utf-8")
        temp_path.replace(CATALOG_CACHE_FILE)
    except Exception as exc:
        print(f"Catalog cache save failed: {exc}", flush=True)


def fetch_radio_browser_catalog(country_code: str = "", limit: int = 20000, on_progress=None) -> list[dict]:
    headers = {"User-Agent": "RADIO-WORLD-FREE/1.0 (RADIO-WORLD-FREE)"}
    hosts = _radio_browser_api_hosts()
    if not hosts:
        raise RuntimeError("Could not discover Radio Browser servers (DNS)")

    path = f"/json/stations/bycountrycodeexact/{country_code}" if country_code else "/json/stations/search"
    stations: list[dict] = []
    seen: set[str] = set()
    batch_size = 1000
    offset = 0

    while len(stations) < limit:
        current_limit = min(batch_size, limit - len(stations))
        params = {
            "limit": current_limit,
            "offset": offset,
            "hidebroken": "true",
            "order": "name",
            "reverse": "false",
        }
        raw = None
        errors = []
        for host in hosts:
            try:
                response = requests.get(
                    f"https://{host}{path}", params=params,
                    headers=headers, timeout=(6, 15),
                )
                response.raise_for_status()
                candidate = response.json()
                if not isinstance(candidate, list):
                    raise ValueError("The API returned an unexpected response")
                raw = candidate
                break
            except Exception as exc:
                errors.append(f"{host}: {type(exc).__name__}: {exc}")

        if raw is None:
            for host in hosts:
                try:
                    response = requests.get(
                        f"http://{host}{path}", params=params,
                        headers=headers, timeout=(6, 15),
                    )
                    response.raise_for_status()
                    candidate = response.json()
                    if isinstance(candidate, list):
                        raw = candidate
                        break
                except Exception as exc:
                    errors.append(f"http://{host}: {type(exc).__name__}: {exc}")

        if raw is None:
            if stations:
                print("Partial catalog kept after mirror error: " + " | ".join(errors[-2:]), flush=True)
                break
            raise RuntimeError("All Radio Browser mirrors are unavailable: " + " | ".join(errors[-4:]))
        if not raw:
            break

        added = 0
        for item in raw:
            station = _convert_station(item)
            if not station:
                continue
            key = station["stationuuid"]
            if key in seen:
                continue
            seen.add(key)
            stations.append(station)
            added += 1

        if on_progress:
            on_progress(len(stations), "Radio Browser (backup)")
        if len(raw) < current_limit:
            break
        offset += len(raw)
        if added == 0:
            break

    return stations


def fetch_catalog(country_code: str = "", limit: int = 20000, on_progress=None) -> tuple[list[dict], str]:
    """Primary: OnlineRadios.app (HTTPS only). Fallback: Radio Browser (HTTPS only)."""
    source_used = "OnlineRadios.app"
    try:
        stations = fetch_onlineradios_catalog(
            country_code=country_code,
            limit=limit,
            on_progress=on_progress,
        )
    except Exception as primary_exc:
        print(f"OnlineRadios.app fallback to Radio Browser: {primary_exc}", flush=True)
        source_used = "Radio Browser (backup)"
        stations = fetch_radio_browser_catalog(
            country_code=country_code,
            limit=limit,
            on_progress=on_progress,
        )

    stations = filter_https_stations(stations)
    if not country_code:
        stations = merge_stations_unique(stations, filter_https_stations(EXTRA_STATIONS))
    return stations, source_used


def group_by_genre(stations: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    seen_in_genre: dict[str, set[str]] = defaultdict(set)

    for st in stations:
        tags_text = st.get("tags", "")
        matched_genres = []
        for g in MAIN_GENRES:
            if g in tags_text:
                matched_genres.append(g.title())
        if not matched_genres:
            first_tag = tags_text.split(",")[0].strip() if tags_text else ""
            matched_genres.append(first_tag.title() if first_tag else "Other")

        for genre_name in matched_genres:
            key = st["stationuuid"]
            if key not in seen_in_genre[genre_name]:
                seen_in_genre[genre_name].add(key)
                grouped[genre_name].append(st)

    ordered: dict[str, list[dict]] = {}
    for g in MAIN_GENRES:
        g_title = g.title()
        if g_title in grouped:
            ordered[g_title] = grouped[g_title]
    for g_title in sorted(grouped.keys()):
        if g_title not in ordered:
            ordered[g_title] = grouped[g_title]
    return ordered


def group_by_country(stations: list[dict]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    seen_in_country: dict[str, set[str]] = defaultdict(set)

    for st in stations:
        country_name = normalize_country_name(st.get("country") or "")
        key = st["stationuuid"]
        if key not in seen_in_country[country_name]:
            seen_in_country[country_name].add(key)
            grouped[country_name].append(st)

    ordered: dict[str, list[dict]] = {}
    for c_name in sorted(grouped.keys(), key=lambda s: s.lower()):
        ordered[c_name] = grouped[c_name]
    return ordered


# ---------------------------------------------------------------------------
# Lazy Radio Browser client: countries list first, stations of one country only
# when its folder is opened. Everything is cached on disk and fetched with a
# sticky fast mirror, so the UI never waits for the whole catalogue.
# ---------------------------------------------------------------------------
RB_HEADERS = {"User-Agent": "RADIO-WORLD-FREE/1.0 (RADIO-WORLD-FREE)"}
RB_COUNTRIES_FILE = DATA_DIR / "rb_countries.json"
RB_HOSTS_FILE = DATA_DIR / "rb_hosts.json"
RB_COUNTRIES_TTL = 7 * 86400
RB_STATIONS_TTL = 2 * 86400
RB_HOSTS_TTL = 86400
RB_PAGE_SIZE = 300
RB_FALLBACK_HOSTS = [
    "de1.api.radio-browser.info",
    "nl1.api.radio-browser.info",
    "all.api.radio-browser.info",
]
_RB_HOSTS: list[str] = []
_RB_HOSTS_LOCK = threading.Lock()


def rb_cache_read(path: Path, ttl: float) -> tuple[dict | None, bool]:
    """Return (data, is_fresh). Stale data is still returned for offline use."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None, False
    if not isinstance(data, dict):
        return None, False
    try:
        fresh = (time.time() - float(data.get("ts", 0))) < ttl
    except (TypeError, ValueError):
        fresh = False
    return data, fresh


def rb_cache_write(path: Path, payload: dict) -> None:
    try:
        payload = dict(payload)
        payload["ts"] = time.time()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        print(f"Radio Browser cache write failed: {type(exc).__name__}: {exc}", flush=True)


PINNED_COUNTRIES_FILE = DATA_DIR / "pinned_countries.json"


def load_pinned_countries() -> list[str]:
    try:
        data = json.loads(PINNED_COUNTRIES_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            result: list[str] = []
            for item in data:
                code = str(item or "").strip().upper()
                if len(code) == 2 and code not in result:
                    result.append(code)
            return result
    except Exception:
        pass
    return []


def save_pinned_countries(codes: list[str]) -> None:
    try:
        PINNED_COUNTRIES_FILE.parent.mkdir(parents=True, exist_ok=True)
        PINNED_COUNTRIES_FILE.write_text(json.dumps(list(codes)), encoding="utf-8")
    except Exception as exc:
        print(f"Pinned countries save failed: {type(exc).__name__}: {exc}", flush=True)


def rb_country_cache_path(code: str) -> Path:
    return DATA_DIR / f"rb_country_{re.sub(r'[^A-Z0-9]', '', (code or '').upper())}.json"


def _rb_get_hosts(force: bool = False) -> list[str]:
    with _RB_HOSTS_LOCK:
        if _RB_HOSTS and not force:
            return list(_RB_HOSTS)
        if not force:
            data, fresh = rb_cache_read(RB_HOSTS_FILE, RB_HOSTS_TTL)
            if data and fresh and isinstance(data.get("hosts"), list) and data["hosts"]:
                _RB_HOSTS[:] = [str(h) for h in data["hosts"]]
                return list(_RB_HOSTS)
        hosts: list[str] = []
        try:
            hosts = _radio_browser_api_hosts()
        except Exception as exc:
            print(f"Radio Browser discovery failed: {type(exc).__name__}: {exc}", flush=True)
        for host in RB_FALLBACK_HOSTS:
            if host not in hosts:
                hosts.append(host)
        _RB_HOSTS[:] = hosts
        rb_cache_write(RB_HOSTS_FILE, {"hosts": hosts})
        return list(hosts)


def _rb_get_json(path: str, params: dict | None = None):
    """GET from the fastest working mirror; remember it for next calls."""
    last_error: Exception | None = None
    for attempt in range(2):
        hosts = _rb_get_hosts(force=(attempt == 1))
        for host in hosts[:6]:
            try:
                response = requests.get(
                    f"https://{host}{path}",
                    params=params,
                    headers=RB_HEADERS,
                    timeout=(4, 15),
                )
                response.raise_for_status()
                data = response.json()
                with _RB_HOSTS_LOCK:
                    if host in _RB_HOSTS and _RB_HOSTS[0] != host:
                        _RB_HOSTS.remove(host)
                        _RB_HOSTS.insert(0, host)
                return data
            except Exception as exc:
                last_error = exc
    raise RuntimeError(f"Radio Browser unavailable: {type(last_error).__name__}: {last_error}")


def rb_read_countries_cache() -> tuple[list[dict], bool]:
    data, fresh = rb_cache_read(RB_COUNTRIES_FILE, RB_COUNTRIES_TTL)
    items = data.get("items") if data else None
    if isinstance(items, list):
        return [c for c in items if isinstance(c, dict) and c.get("code")], fresh
    return [], False


def rb_fetch_countries() -> list[dict]:
    """Download the list of countries (small request), cache it, return it."""
    raw = _rb_get_json("/json/countries", {"hidebroken": "true", "order": "name"})
    if not isinstance(raw, list):
        raise ValueError("Unexpected /json/countries response")
    items: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        code = str(item.get("iso_3166_1") or "").strip().upper()
        name = str(item.get("name") or "").strip()
        try:
            count = int(item.get("stationcount") or 0)
        except (TypeError, ValueError):
            count = 0
        if len(code) == 2 and name and count > 0:
            items.append({"code": code, "name": name, "count": count})
    items.sort(key=lambda c: c["name"].lower())
    if not items:
        raise ValueError("Radio Browser returned no countries")
    rb_cache_write(RB_COUNTRIES_FILE, {"items": items})
    return items


RB_SEARCH_LIMIT = 400


def rb_search_stations(query: str) -> list[dict]:
    """Search station names in ALL countries (server side), most popular first."""
    raw = _rb_get_json(
        "/json/stations/search",
        {
            "name": query,
            "limit": RB_SEARCH_LIMIT,
            "hidebroken": "true",
            "order": "votes",
            "reverse": "true",
        },
    )
    if not isinstance(raw, list):
        raise ValueError("Unexpected search response")
    stations: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        station = _convert_station(item) if isinstance(item, dict) else None
        if station and station["stationuuid"] not in seen:
            seen.add(station["stationuuid"])
            stations.append(station)
    return stations


def rb_fetch_country_page(code: str, offset: int = 0) -> tuple[list[dict], int]:
    """One page of a country's stations, most popular first. Returns (stations, raw_count)."""
    raw = _rb_get_json(
        f"/json/stations/bycountrycodeexact/{code}",
        {
            "limit": RB_PAGE_SIZE,
            "offset": offset,
            "hidebroken": "true",
            "order": "votes",
            "reverse": "true",
        },
    )
    if not isinstance(raw, list):
        raise ValueError("Unexpected stations response")
    stations: list[dict] = []
    seen: set[str] = set()
    for item in raw:
        station = _convert_station(item) if isinstance(item, dict) else None
        if station and station["stationuuid"] not in seen:
            seen.add(station["stationuuid"])
            stations.append(station)
    return stations, len(raw)



class StreamRecorder:
    def __init__(self):
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self.is_recording = False
        self.last_file: str | None = None
        self.last_error: str | None = None

    def _has_ffmpeg(self) -> bool:
        try:
            res = subprocess.run(
                ["ffmpeg", "-version"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            return res.returncode == 0
        except Exception:
            return False

    @staticmethod
    def _notify(on_status, message: str):
        if on_status:
            try:
                on_status(message)
            except Exception as exc:
                print(f"Recorder status callback failed: {type(exc).__name__}: {exc}", flush=True)

    def start(self, stream_url: str, station_name: str, on_status=None):
        self.stop()
        try:
            rec_dir = get_recordings_dir()
            out_path = get_next_recording_path(rec_dir)
        except Exception as exc:
            self.is_recording = False
            self.last_error = f"Cannot create recordings folder: {type(exc).__name__}: {exc}"
            self._notify(on_status, f"Record error: {self.last_error}")
            print(self.last_error, flush=True)
            return

        stop_event = threading.Event()
        self._stop_event = stop_event
        self.last_file = str(out_path)
        self.last_error = None
        self.is_recording = True
        self._notify(on_status, f"Starting recording: {out_path}")
        print(f"REC: starting station={station_name!r} output={out_path}", flush=True)

        def _worker():
            succeeded = False
            stopped = False
            error_text = None
            proc = None
            ffmpeg_log = out_path.with_suffix(".ffmpeg.log")
            try:
                if self._has_ffmpeg():
                    print("REC: FFmpeg found; launching", flush=True)
                    with ffmpeg_log.open("w", encoding="utf-8", errors="replace") as log_file:
                        proc = subprocess.Popen(
                            [
                                "ffmpeg", "-y", "-nostdin", "-i", stream_url,
                                "-vn", "-acodec", "libmp3lame", "-b:a", "128k",
                                str(out_path),
                            ],
                            stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL,
                            stderr=log_file,
                        )
                        self._proc = proc
                        while not stop_event.is_set() and proc.poll() is None:
                            time.sleep(0.2)
                        if stop_event.is_set() and proc.poll() is None:
                            proc.terminate()
                            try:
                                proc.wait(timeout=3)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                                proc.wait(timeout=2)
                        return_code = proc.poll()

                    stopped = stop_event.is_set()
                    if return_code == 0 or (stopped and out_path.exists() and out_path.stat().st_size > 0):
                        succeeded = out_path.exists() and out_path.stat().st_size > 0
                    elif not stopped:
                        try:
                            details = ffmpeg_log.read_text(encoding="utf-8", errors="replace")[-1800:]
                        except Exception:
                            details = "No FFmpeg diagnostic output."
                        print(f"REC: FFmpeg exited with code {return_code}: {details}", flush=True)
                        raise RuntimeError(
                            f"FFmpeg exited with code {return_code}. Details: {details.strip()}"
                        )
                    if ffmpeg_log.exists():
                        ffmpeg_log.unlink(missing_ok=True)
                else:
                    print("REC: FFmpeg not found; saving stream with requests", flush=True)
                    self._record_with_requests(stream_url, out_path, stop_event)
                    succeeded = out_path.exists() and out_path.stat().st_size > 0

                stopped = stop_event.is_set()
                if not succeeded and not stopped:
                    raise RuntimeError("The stream ended without producing an audio file.")
            except Exception as exc:
                error_text = f"{type(exc).__name__}: {exc}"
                self.last_error = error_text
                print(f"REC ERROR: {error_text}", flush=True)
                print(traceback.format_exc(), flush=True)
            finally:
                self._proc = None
                self.is_recording = False
                if error_text:
                    if out_path.exists() and out_path.stat().st_size == 0:
                        out_path.unlink(missing_ok=True)
                    self._notify(on_status, f"Record error: {error_text}")
                elif succeeded:
                    self._notify(on_status, f"Saved: {out_path}")
                    print(f"REC: saved bytes={out_path.stat().st_size} path={out_path}", flush=True)
                else:
                    self._notify(on_status, "Recording stopped; no audio data was saved.")
                    print("REC: stopped without a non-empty output file", flush=True)

        self._thread = threading.Thread(target=_worker, name="RadioStreamRecorder", daemon=True)
        self._thread.start()

    def _record_with_requests(self, stream_url: str, out_path: Path, stop_event: threading.Event):
        headers = {"User-Agent": "RADIO-WORLD-FREE/1.0"}
        with requests.get(stream_url, headers=headers, stream=True, timeout=(10, 30)) as response:
            response.raise_for_status()
            bytes_written = 0
            with out_path.open("wb") as output:
                for chunk in response.iter_content(chunk_size=16384):
                    if stop_event.is_set():
                        break
                    if chunk:
                        output.write(chunk)
                        bytes_written += len(chunk)
                        if bytes_written and bytes_written % (1024 * 1024) < len(chunk):
                            print(f"REC: received {bytes_written} bytes", flush=True)
                output.flush()
                os.fsync(output.fileno())
            if bytes_written == 0 and not stop_event.is_set():
                raise RuntimeError("The radio server returned an empty stream.")

    def stop(self):
        stop_event = self._stop_event
        stop_event.set()
        proc = self._proc
        if proc and proc.poll() is None:
            try:
                proc.terminate()
            except Exception as exc:
                print(f"REC: terminate failed: {type(exc).__name__}: {exc}", flush=True)
        # The worker owns final state and file cleanup. Do not mark the button
        # idle before the worker has actually finished stopping.


def make_padding(left=0, top=0, right=0, bottom=0):
    if hasattr(ft.padding, "only"):
        return ft.padding.only(left=left, top=top, right=right, bottom=bottom)
    if hasattr(ft.padding, "all"):
        if left == top == right == bottom:
            return ft.padding.all(left)
    return left


def make_radius(value: int):
    if hasattr(ft, "border_radius") and hasattr(ft.border_radius, "all"):
        return ft.border_radius.all(value)
    return value


def get_contain_fit():
    if hasattr(ft, "BoxFit") and hasattr(ft.BoxFit, "CONTAIN"):
        return ft.BoxFit.CONTAIN
    if hasattr(ft, "ImageFit") and hasattr(ft.ImageFit, "CONTAIN"):
        return ft.ImageFit.CONTAIN
    return "contain"


def get_hands_icon():
    for attr in ("VOLUNTEER_ACTIVISM", "HANDSHAKE", "PAN_TOOL", "FAVORITE"):
        icon_val = getattr(ft.Icons, attr, None)
        if icon_val is not None:
            return icon_val
    return ft.Icons.SEARCH


def make_primary_button(label: str, on_click, style=None, expand=False):
    btn_cls = getattr(ft, "Button", None) or getattr(ft, "ElevatedButton")
    for kwargs in (
        {"content": ft.Text(label, size=11, weight=ft.FontWeight.BOLD), "on_click": on_click, "style": style, "expand": expand},
        {"text": label, "on_click": on_click, "style": style, "expand": expand},
    ):
        try:
            return btn_cls(**kwargs)
        except TypeError:
            continue
    return btn_cls(on_click=on_click)


def make_action_button(label: str, icon_name, on_click, icon_color=None, text_color=None, style=None, expand=False, label_size=11):
    # Keep action captions on one line on narrow Android screens.
    label_ctrl = ft.Text(
        label,
        size=label_size,
        color=text_color,
        max_lines=1,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    icon_ctrl = ft.Icon(icon_name, size=18, color=icon_color)
    row_content = ft.Column(
        spacing=2,
        tight=True,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[icon_ctrl, label_ctrl],
    )
    btn_cls = getattr(ft, "TextButton", None) or getattr(ft, "Button")
    for kwargs in (
        {"content": row_content, "on_click": on_click, "style": style, "expand": expand},
        {"text": label, "icon": icon_name, "on_click": on_click, "style": style, "expand": expand},
    ):
        try:
            btn = btn_cls(**kwargs)
            return btn, label_ctrl, icon_ctrl
        except TypeError:
            continue
    btn = btn_cls(on_click=on_click)
    return btn, label_ctrl, icon_ctrl


def set_button_label(btn, label_ctrl, text: str, color=None):
    label_ctrl.value = text
    if color is not None:
        label_ctrl.color = color
    if hasattr(btn, "text"):
        try:
            btn.text = text
        except Exception:
            pass


class ExternalAudioPlayer:
    """Small mpv/ffplay adapter with the same src/update/play/pause API used below."""

    def __init__(self, executable: str):
        self.executable = executable
        self.src = ""
        self.process = None
        self.on_state_changed = None

    def update(self):
        # The URL is read when play() is called.
        return None

    def play(self):
        self.pause()
        if self.executable.endswith("mpv") or Path(self.executable).name == "mpv":
            command = [
                self.executable, "--no-video", "--really-quiet",
                "--cache=yes", "--cache-secs=8", self.src,
            ]
        else:
            command = [
                self.executable, "-nodisp", "-loglevel", "error",
                "-reconnect", "1", "-reconnect_streamed", "1",
                "-reconnect_delay_max", "5", "-i", self.src,
            ]
        try:
            self.process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                start_new_session=(os.name != "nt"),
            )
        except Exception as exc:
            print(f"External audio start failed: {type(exc).__name__}: {exc}", flush=True)
            raise

    def pause(self):
        """Stop this player's process tree before another stream is started."""
        proc = self.process
        self.process = None
        if proc is None:
            return

        # mpv/ffplay are started in a separate session on Linux. Terminating
        # the whole process group prevents a child process from keeping audio.
        if os.name != "nt" and getattr(proc, "pid", None):
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass
        else:
            try:
                proc.terminate()
            except Exception:
                pass

        try:
            proc.wait(timeout=3)
        except Exception:
            if os.name != "nt" and getattr(proc, "pid", None):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except Exception:
                    try:
                        proc.kill()
                    except Exception:
                        pass
            else:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                proc.wait(timeout=1)
            except Exception:
                pass

    def stop(self):
        # Keep stop() as an explicit alias for backends that expose it.
        self.pause()



class AndroidMediaSessionPlayer:
    """Python adapter for the native Android Media3 MediaSessionService."""

    is_native_media_session = True

    def __init__(self, page: ft.Page):
        from radio_media_session import RadioMediaSession

        try:
            fix_broken_event_annotations(RadioMediaSession)
        except Exception as exc:
            print(f"Event annotation fix skipped: {type(exc).__name__}: {exc}", flush=True)

        self.src = ""
        self.title = "RADIO-WORLD-FREE"
        self.country = ""  # shown in the home screen widget / notification
        # Set by main(): called with "next" / "previous" when the user taps
        # the buttons in the notification shade, lock screen or a headset.
        self.on_media_command = None
        self.service = RadioMediaSession()
        try:
            self.service.on_media_command = self._dispatch_media_command
        except Exception:
            pass
        try:
            if self.service not in page.services:
                page.services.append(self.service)
        except Exception:
            pass

    @staticmethod
    def _extract_command(e) -> str:
        """Command name from a typed event (.command) or from plain event data."""
        command = getattr(e, "command", None)
        if command:
            return str(command).strip().lower()
        data = getattr(e, "data", None)
        if isinstance(data, str) and data.strip().startswith("{"):
            try:
                data = json.loads(data)
            except ValueError:
                pass
        if isinstance(data, dict):
            data = data.get("command") or data.get("data") or ""
        return str(data or "").strip().lower()

    async def _dispatch_media_command(self, e):
        # Never let an exception escape into Flet: it would show the red
        # "Error running app" screen and freeze the whole application.
        try:
            callback = self.on_media_command
            if callback is None:
                return
            command = self._extract_command(e)
            if not command:
                return
            result = callback(command)
            if asyncio.iscoroutine(result):
                await result
        except Exception as exc:
            print(f"Media command dispatch failed: {type(exc).__name__}: {exc}", flush=True)

    def update(self):
        return None

    async def play(self):
        if not self.src:
            raise RuntimeError("No stream URL was supplied to MediaSessionService")
        await self.service.play(self.src, self.title, self.country)

    async def pause(self):
        await self.service.pause()

    async def stop(self):
        # Clear the current item. MediaSessionService removes its notification
        # after playback has stopped; the service can accept the next station.
        await self.service.stop()


def build_audio_player(page: ft.Page):
    """Use native Media3 service on Android and the existing desktop backends elsewhere."""
    if is_android_env():
        try:
            print("Audio backend: native Android Media3 MediaSessionService", flush=True)
            return AndroidMediaSessionPlayer(page)
        except Exception as exc:
            print(f"Android MediaSessionService initialization failed: {type(exc).__name__}: {exc}", flush=True)
            return None

    if os.name != "nt":
        for executable_name in ("mpv", "ffplay"):
            executable = shutil.which(executable_name)
            if executable:
                print(f"Audio backend: {executable_name}", flush=True)
                return ExternalAudioPlayer(executable)

    try:
        import flet_audio as fta
        player = fta.Audio(src="", autoplay=False)
        # Flet Audio is a service in Flet 1.x.
        page.services.append(player)
        print("Audio backend: Flet Audio / GStreamer", flush=True)
        return player
    except Exception as exc:
        print(f"Audio player initialization failed: {type(exc).__name__}: {exc}", flush=True)
        return None


def main(page: ft.Page):
    try:
        def _handle_page_error(e):
            err_raw = str(getattr(e, "data", "") or e)
            print("FLET PAGE ERROR:", err_raw, flush=True)
            if "gst-core-error-quark" in err_raw or "LinuxAudioError" in err_raw:
                print(
                    "HINT: Install GStreamer plugins on Linux: "
                    "sudo apt install -y gstreamer1.0-plugins-base gstreamer1.0-plugins-good "
                    "gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly gstreamer1.0-libav",
                    flush=True,
                )

        page.on_error = _handle_page_error
        ensure_dirs()
        # Sleep timer state. The task is cancelled by a manual STOP or when
        # the user replaces the timer with a new duration.
        sleep_timer_task = None
        sleep_timer_deadline = None
        sleep_timer_token = 0
        android_mode = is_android_env()
        page.title = "RADIO-WORLD-FREE - 1"
        page.theme_mode = ft.ThemeMode.DARK
        page.bgcolor = ft.Colors.BLACK
        # Android content is inset by SafeArea below; do not add a second
        # manual inset that would shift the controls unpredictably.
        page.padding = 0 if android_mode else make_padding(10, 10, 10, 10)
        page.spacing = 8

        if not android_mode:
            try:
                page.window.width = 390
                page.window.height = 844
                page.window.resizable = True
            except Exception:
                pass

        all_stations: list[dict] = load_catalog_cache()
        favorites: list[dict] = filter_https_stations(load_favorites())
        playlist: list[dict] = filter_https_stations(load_playlist())
        custom_playlists: list[dict] = load_custom_playlists()
        expanded_playlists: set[str] = set()
        # Radio Browser (countries -> stations), filled lazily.
        rb_countries: list[dict] = []
        rb_stations: dict[str, list[dict]] = {}
        rb_next_offset: dict[str, int] = {}
        rb_exhausted: set[str] = set()
        rb_loading: set[str] = set()
        rb_errors: dict[str, str] = {}
        expanded_countries: set[str] = set()
        rb_state = {"loading": False, "error": ""}
        country_header_cache: dict[tuple, ft.Control] = {}
        # "Hold to open menu" progress fills of the country headers (per code).
        country_fills: dict[str, list[ft.Container]] = {}
        # Blinking "MENU" labels of the country headers (per code).
        country_menu_labels: dict[str, list[ft.Container]] = {}
        pinned_countries: list[str] = load_pinned_countries()   # newest pin first
        country_filter: dict[str, str | None] = {"code": None}  # "Show only this country"
        hold_state = {"token": 0}
        # Global search: query -> {country code: [stations]} (fetched from the API).
        rb_search_cache: dict[str, dict[str, list[dict]]] = {}
        search_state = {"token": 0, "loading": "", "error": ""}
        _cached_countries, rb_countries_fresh = rb_read_countries_cache()
        rb_countries[:] = _cached_countries
        # Render playlist rows in small batches: creating thousands of Flet
        # controls at once freezes the UI on modest desktop machines.
        visible_station_limits: dict[str, int] = {}
        STATIONS_PER_BATCH = 80
        active_tab: str = "all"  # "all" или "favorites"
        current_station: dict | None = None
        is_playing: bool = False
        is_paused: bool = False
        # Live equalizer bars belonging to the currently highlighted station.
        equalizer_bars: list[ft.Container] = []
        equalizer_animation_started = False
        rec_blink_on: bool = True
        favorite_flash_active: bool = False
        contain_fit = get_contain_fit()
        playback_lock = asyncio.Lock()
        playback_token: int = 0
        playback_confirmed_token: int = 0
        playback_request_token: int = 0
        auto_failover_seen: set[str] = set()
        reconnect_attempts: int = 0
        # Ignore delayed state events generated while intentionally replacing
        # a station. Some Android audio backends report stop/pause as
        # completed/error after the next station has already been selected.
        ignore_audio_events_until: float = 0.0

        recorder = StreamRecorder()
        audio_player = build_audio_player(page)

        # Stop audio whenever the Flet page disconnects (including closing
        # the desktop window). atexit and SIGTERM cover application shutdown
        # paths where the page callback is not delivered.
        _audio_shutdown_done = False

        def _shutdown_audio():
            nonlocal _audio_shutdown_done
            if _audio_shutdown_done:
                return
            _audio_shutdown_done = True
            if audio_player is None:
                return
            if android_mode and getattr(audio_player, "is_native_media_session", False) and is_playing:
                print("Leaving native Android MediaSessionService running during UI shutdown", flush=True)
                return
            stop_method = getattr(audio_player, "stop", None)
            if not callable(stop_method):
                stop_method = getattr(audio_player, "pause", None)
            if callable(stop_method):
                try:
                    result = stop_method()
                    if asyncio.iscoroutine(result):
                        try:
                            loop = asyncio.get_running_loop()
                            loop.create_task(result)
                        except RuntimeError:
                            asyncio.run(result)
                except Exception as exc:
                    print(f"Audio shutdown error: {type(exc).__name__}: {exc}", flush=True)

        atexit.register(_shutdown_audio)

        def _handle_process_signal(signum, _frame):
            _shutdown_audio()
            raise SystemExit(0)

        # Closing the terminal sends SIGHUP to foreground processes. MPV/ffplay
        # run in their own session, so they do not receive that signal with the
        # Python process; catch it here and explicitly stop their process group.
        _shutdown_signals = [signal.SIGTERM, signal.SIGINT]
        if hasattr(signal, "SIGHUP"):
            _shutdown_signals.append(signal.SIGHUP)
        for _sig in _shutdown_signals:
            try:
                signal.signal(_sig, _handle_process_signal)
            except (ValueError, OSError):
                pass

        async def _handle_page_disconnect(_event):
            nonlocal _audio_shutdown_done
            if _audio_shutdown_done:
                return
            # The native MediaSessionService owns Android playback independently
            # of the Flet page and must survive a temporary UI disconnect.
            if android_mode and is_playing and getattr(audio_player, "is_native_media_session", False):
                print(
                    "Flet page disconnected; keeping Android background radio alive",
                    flush=True,
                )
                return
            _audio_shutdown_done = True
            if audio_player is None:
                return
            stop_method = getattr(audio_player, "stop", None)
            if not callable(stop_method):
                stop_method = getattr(audio_player, "pause", None)
            if callable(stop_method):
                try:
                    result = stop_method()
                    if asyncio.iscoroutine(result):
                        await asyncio.wait_for(result, timeout=4.0)
                except Exception as exc:
                    print(f"Audio disconnect cleanup error: {type(exc).__name__}: {exc}", flush=True)

        try:
            page.on_disconnect = _handle_page_disconnect
        except Exception:
            pass

        outline_border = ft.OutlineInputBorder() if hasattr(ft, "OutlineInputBorder") else ft.InputBorder.OUTLINE

        def _on_search_change(_e):
            clear_search_btn.visible = bool(search_field.value)
            search_state["token"] += 1
            query = (search_field.value or "").strip().lower()
            search_state["error"] = ""
            if len(query) >= 2 and query not in rb_search_cache:
                search_state["loading"] = query     # show "Searching…" right away
                page.run_task(_run_global_search, search_state["token"], query)
            else:
                search_state["loading"] = ""
            refresh_list_ui()

        def _clear_search(_e):
            search_field.value = ""
            clear_search_btn.visible = False
            search_state["token"] += 1
            search_state["loading"] = ""
            search_state["error"] = ""
            refresh_list_ui()

        # "X" at the end of the search field: wipes the whole query.
        clear_search_btn = ft.IconButton(
            icon=ft.Icons.CLOSE,
            icon_size=18,
            width=32,
            height=32,
            padding=0,
            tooltip="Clear",
            visible=False,
            on_click=_clear_search,
        )

        search_field = ft.TextField(
            hint_text="find",
            prefix_icon=ft.Icons.SEARCH,
            suffix=clear_search_btn,
            dense=True,
            expand=True,
            border=outline_border,
            on_change=_on_search_change,
        )

        paypal_email = "Visioner60@gmail.com"
        # Shown in the Support dialog. Change these two lines when needed.
        APP_LICENSE = "GNU GPL v3.0"
        GITHUB_URL = "https://github.com/Visioner60kst/RADIO-WORLD-FREE-1"
        support_message_en = (
            "This app is free. You can support the author in developing the app, "
            "or simply say thank you.\n\n"
            f"PayPal: {paypal_email}"
        )

        def _read_system_clipboard_pc() -> str:
            if os.name == "nt":
                try:
                    res = subprocess.run(
                        [
                            "powershell",
                            "-NoProfile",
                            "-Command",
                            "Get-Clipboard -Raw",
                        ],
                        capture_output=True,
                        text=True,
                        timeout=4,
                    )
                    if res.returncode == 0 and res.stdout:
                        return res.stdout
                except Exception:
                    pass
            else:
                for cmd in (["xclip", "-o", "-selection", "clipboard"], ["xsel", "-ob"]):
                    try:
                        res = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
                        if res.returncode == 0 and res.stdout:
                            return res.stdout
                    except Exception:
                        continue
            try:
                import tkinter as tk

                r = tk.Tk()
                r.withdraw()
                txt = r.clipboard_get()
                r.destroy()
                return str(txt or "")
            except Exception:
                return ""

        def _write_system_clipboard_pc(text: str):
            if os.name == "nt":
                try:
                    subprocess.run(
                        ["clip"],
                        input=text.encode("utf-16le"),
                        check=True,
                        timeout=3,
                    )
                    return
                except Exception:
                    pass
            try:
                import tkinter as tk

                r = tk.Tk()
                r.withdraw()
                r.clipboard_clear()
                r.clipboard_append(text)
                r.update()
                r.destroy()
            except Exception:
                pass

        def copy_paypal_email(_e=None):
            _write_system_clipboard_pc(paypal_email)
            try:
                if hasattr(page, "set_clipboard"):
                    res = page.set_clipboard(paypal_email)
                    if asyncio.iscoroutine(res) and hasattr(page, "run_task"):
                        async def _await_clip_1():
                            await res
                        page.run_task(_await_clip_1)
            except Exception:
                pass
            try:
                if hasattr(page, "clipboard") and hasattr(page.clipboard, "set"):
                    res = page.clipboard.set(paypal_email)
                    if asyncio.iscoroutine(res) and hasattr(page, "run_task"):
                        async def _await_clip_2():
                            await res
                        page.run_task(_await_clip_2)
            except Exception:
                pass

        def open_support_dialog(_e):
            email_field = ft.TextField(
                value=paypal_email,
                read_only=True,
                dense=True,
                border=outline_border,
            )

            def _close_dlg(_ev=None):
                dlg.open = False
                page.update()

            def _copy_and_notify(_ev=None):
                copy_paypal_email()
                page.update()

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("Support", weight=ft.FontWeight.BOLD, size=16),
                content=ft.Column(
                    tight=True,
                    spacing=10,
                    controls=[
                        ft.Text(support_message_en, size=13, selectable=True),
                        email_field,
                        ft.Divider(height=1),
                        ft.Text(f"License: {APP_LICENSE}", size=12, color=ft.Colors.GREY_400),
                        (
                            ft.Text(
                                size=12,
                                spans=[
                                    ft.TextSpan("Source code (GitHub): ", style=ft.TextStyle(color=ft.Colors.GREY_400)),
                                    ft.TextSpan(
                                        GITHUB_URL,
                                        url=GITHUB_URL,
                                        style=ft.TextStyle(
                                            color=ft.Colors.BLUE_300,
                                            decoration=ft.TextDecoration.UNDERLINE,
                                        ),
                                    ),
                                ],
                            )
                            if GITHUB_URL
                            else ft.Text(
                                "Source code (GitHub): coming soon",
                                size=12,
                                color=ft.Colors.GREY_400,
                            )
                        ),
                    ],
                ),
                actions=[
                    ft.TextButton("COPY PAYPAL", on_click=_copy_and_notify),
                    ft.TextButton("CLOSE", on_click=_close_dlg),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        def open_playlist_settings_dialog(_e=None):
            nonlocal custom_playlists, expanded_playlists

            pl_name_field = ft.TextField(
                label="Playlist name",
                hint_text="e.g. Rock & Pop",
                dense=True,
                border=outline_border,
            )
            pl_content_field = ft.TextField(
                label="Playlist stations (M3U, 'Name | https://url', or https://url per line)",
                hint_text="#EXTINF:-1,My Radio\nhttps://example.com/stream\n\nor:\nMy Radio | https://example.com/stream",
                multiline=True,
                min_lines=5,
                max_lines=8,
                border=outline_border,
            )
            pl_info_text = ft.Text(
                f"Playlists: {len(custom_playlists)}",
                size=12,
                color=ft.Colors.GREY_400,
            )
            existing_col = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, height=140)

            def _apply_pasted_text(pasted: str, suggested_name: str = ""):
                if not pasted:
                    pl_info_text.value = "Clipboard is empty"
                    pl_info_text.color = ft.Colors.AMBER_400
                    page.update()
                    return
                if suggested_name and not (pl_name_field.value or "").strip():
                    pl_name_field.value = suggested_name
                current_val = pl_content_field.value or ""
                if current_val.strip():
                    pl_content_field.value = current_val.rstrip() + "\n" + pasted.strip()
                else:
                    pl_content_field.value = pasted.strip()
                pl_info_text.value = "Loaded playlist text"
                pl_info_text.color = ft.Colors.GREEN_400
                page.update()

            file_picker_holder = {"fp": None}

            def _get_file_picker():
                fp = file_picker_holder["fp"]
                if fp is None:
                    fp = ft.FilePicker()
                    file_picker_holder["fp"] = fp
                if fp not in page.services:
                    page.services.append(fp)
                    page.update()
                return fp

            def _pick_file_via_tkinter():
                # Desktop-only fallback; tkinter does not exist on Android.
                import tkinter as tk
                from tkinter import filedialog

                root = tk.Tk()
                root.withdraw()
                chosen = filedialog.askopenfilename(
                    title="Select playlist file",
                    filetypes=[
                        ("Playlist files", "*.m3u *.m3u8 *.txt *.pls"),
                        ("All files", "*.*"),
                    ],
                )
                root.destroy()
                return chosen

            async def _pick_file_async():
                try:
                    fp = _get_file_picker()
                    try:
                        files = await fp.pick_files(
                            dialog_title="Select playlist file",
                            allow_multiple=False,
                            file_type=ft.FilePickerFileType.ANY,
                            with_data=True,
                        )
                    except TypeError:
                        files = await fp.pick_files(
                            dialog_title="Select playlist file",
                            allow_multiple=False,
                            file_type=ft.FilePickerFileType.ANY,
                        )
                    if not files:
                        pl_info_text.value = "No file selected"
                        pl_info_text.color = ft.Colors.GREY_400
                        page.update()
                        return
                    f = files[0]
                    f_path = getattr(f, "path", None)
                    f_bytes = getattr(f, "bytes", None)
                    f_name = getattr(f, "name", "") or ""
                    if f_path and Path(f_path).is_file():
                        stem_name, content_txt = read_local_playlist_file(f_path)
                    elif f_bytes:
                        stem_name = Path(f_name).stem
                        content_txt = decode_playlist_bytes(bytes(f_bytes))
                    else:
                        raise RuntimeError("Could not read selected file")
                    _apply_pasted_text(content_txt, suggested_name=stem_name)
                except Exception as exc:
                    # Last resort on desktop only.
                    try:
                        chosen = _pick_file_via_tkinter()
                        if chosen:
                            stem_name, content_txt = read_local_playlist_file(chosen)
                            _apply_pasted_text(content_txt, suggested_name=stem_name)
                        else:
                            pl_info_text.value = "No file selected"
                            pl_info_text.color = ft.Colors.GREY_400
                            page.update()
                        return
                    except Exception:
                        pass
                    pl_info_text.value = f"File error: {exc}. Use PASTE or long-press in the text box."
                    pl_info_text.color = ft.Colors.RED_400
                    page.update()

            def _on_open_file_clicked(_ev=None):
                page.run_task(_pick_file_async)

            def _on_paste_clicked(_ev=None):
                txt = _read_system_clipboard_pc()
                if txt:
                    _apply_pasted_text(txt)
                    return

                async def _paste_async():
                    clip_val = ""
                    try:
                        if hasattr(page, "get_clipboard"):
                            r = page.get_clipboard()
                            clip_val = await r if asyncio.iscoroutine(r) else (r or "")
                    except Exception:
                        pass
                    if not clip_val:
                        try:
                            if hasattr(page, "clipboard") and hasattr(page.clipboard, "get"):
                                r = page.clipboard.get()
                                clip_val = await r if asyncio.iscoroutine(r) else (r or "")
                        except Exception:
                            pass
                    if not clip_val:
                        try:
                            if hasattr(ft, "Clipboard"):
                                cb = ft.Clipboard()
                                if cb not in page.services:
                                    page.services.append(cb)
                                    page.update()
                                r = cb.get()
                                clip_val = await r if asyncio.iscoroutine(r) else (r or "")
                        except Exception:
                            pass
                    _apply_pasted_text(str(clip_val or ""))

                page.run_task(_paste_async)

            def _delete_playlist(pl_id: str):
                nonlocal custom_playlists, expanded_playlists
                custom_playlists = [p for p in custom_playlists if p.get("id") != pl_id]
                expanded_playlists.discard(pl_id)
                save_custom_playlists(custom_playlists)
                _rebuild_existing_list()
                refresh_list_ui()

            def _rebuild_existing_list():
                existing_col.controls.clear()
                pl_info_text.value = f"Playlists: {len(custom_playlists)}"
                if not custom_playlists:
                    existing_col.controls.append(
                        ft.Text("No custom playlists yet", size=12, color=ft.Colors.GREY_400)
                    )
                else:
                    for item in custom_playlists:
                        existing_col.controls.append(
                            ft.Row(
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                controls=[
                                    ft.Text(
                                        f"{item['name']} ({len(item.get('stations') or [])})",
                                        size=12,
                                        expand=True,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.DELETE_OUTLINE,
                                        icon_size=18,
                                        icon_color=ft.Colors.RED_400,
                                        tooltip="Delete playlist",
                                        on_click=lambda _ev, pid=item["id"]: _delete_playlist(pid),
                                    ),
                                ],
                            )
                        )
                page.update()

            def _add_playlist_clicked(_ev=None):
                nonlocal custom_playlists, expanded_playlists
                new_pl = parse_playlist_text(pl_name_field.value or "", pl_content_field.value or "")
                if not new_pl["stations"]:
                    pl_info_text.value = "No valid HTTP/HTTPS streams found in input"
                    pl_info_text.color = ft.Colors.RED_400
                    page.update()
                    return

                custom_playlists.append(new_pl)
                expanded_playlists.add(new_pl["id"])
                save_custom_playlists(custom_playlists)
                pl_name_field.value = ""
                pl_content_field.value = ""
                pl_info_text.value = f"Added '{new_pl['name']}' ({len(new_pl['stations'])} HTTPS stations)"
                pl_info_text.color = ft.Colors.GREEN_400
                _rebuild_existing_list()
                refresh_list_ui()

            def _close_dlg(_ev=None):
                dlg.open = False
                page.update()

            _rebuild_existing_list()

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("Playlists Settings", weight=ft.FontWeight.BOLD, size=16),
                content=ft.Column(
                    tight=True,
                    spacing=8,
                    scroll=ft.ScrollMode.AUTO,
                    controls=[
                        pl_name_field,
                        ft.Row(
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            controls=[
                                ft.Text("Stations list:", size=12, color=ft.Colors.GREY_300),
                                ft.Row(
                                    spacing=4,
                                    controls=[
                                        ft.TextButton("FILE", icon=ft.Icons.FOLDER_OPEN, on_click=_on_open_file_clicked),
                                        ft.TextButton("PASTE", icon=ft.Icons.CONTENT_PASTE, on_click=_on_paste_clicked),
                                    ],
                                ),
                            ],
                        ),
                        pl_content_field,
                        make_primary_button("ADD PLAYLIST", on_click=_add_playlist_clicked),
                        pl_info_text,
                        existing_col,
                    ],
                ),
                actions=[
                    ft.TextButton("CLOSE", on_click=_close_dlg),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        settings_btn = ft.IconButton(
            icon=ft.Icons.SETTINGS,
            icon_size=22,
            icon_color=ft.Colors.BLUE_700,
            tooltip="Playlists settings",
            on_click=open_playlist_settings_dialog,
        )

        settings_btn.visible = SHOW_CUSTOM_PLAYLISTS

        refresh_btn = ft.IconButton(
            # Open book: closes all opened country folders and scrolls to the top.
            icon=ft.Icons.MENU_BOOK,
            icon_size=22,
            icon_color=ft.Colors.BLUE_700,
            tooltip="Close all countries",
            on_click=lambda _e: page.run_task(collapse_all_countries),
        )

        hands_btn = ft.IconButton(
            # Blue hands icon to match the active PLAYLISTS button.
            icon=get_hands_icon(),
            icon_size=22,
            icon_color=ft.Colors.BLUE_700,
            tooltip="Say thank you / Support",
            on_click=open_support_dialog,
        )

        top_search_row = ft.Row(
            spacing=4,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[search_field, settings_btn, refresh_btn, hands_btn],
        )

        status_bar = ft.Text(
            "loading countries…",
            size=12,
            color=ft.Colors.GREY_400,
            max_lines=2,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        now_playing_text = ft.Text(
            "no play",
            size=13,
            weight=ft.FontWeight.BOLD,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )

        # ListView builds only the rows that are on screen (250 countries stay fast).
        list_container = ft.ListView(expand=True, spacing=4)
        fav_list = ft.ListView(expand=True, spacing=4)
        tab_status: dict[str, str] = {}

        def is_favorite(station: dict | None) -> bool:
            if not station:
                return False
            uid = station.get("stationuuid") or station.get("url")
            return any((item.get("stationuuid") or item.get("url")) == uid for item in favorites)

        def flash_favorite_button():
            nonlocal favorite_flash_active
            favorite_flash_active = True

            async def _clear_favorite_flash():
                nonlocal favorite_flash_active
                await asyncio.sleep(0.35)
                favorite_flash_active = False
                update_bottom_buttons_ui()

            # Flet Page.run_task expects the coroutine function, not an already-created coroutine.
            page.run_task(_clear_favorite_flash)

        def toggle_favorite_station(station: dict):
            nonlocal favorites
            flash_favorite_button()
            uid = station.get("stationuuid") or station.get("url")
            if is_favorite(station):
                favorites = [
                    item for item in favorites if (item.get("stationuuid") or item.get("url")) != uid
                ]
            else:
                favorites.append(station)

            save_favorites(favorites)
            update_bottom_buttons_ui()
            refresh_list_ui()

        def is_in_playlist(station: dict | None) -> bool:
            if not station:
                return False
            uid = station.get("stationuuid") or station.get("url")
            return any((item.get("stationuuid") or item.get("url")) == uid for item in playlist)

        def toggle_playlist_item(station: dict):
            nonlocal playlist
            uid = station.get("stationuuid") or station.get("url")
            if is_in_playlist(station):
                playlist = [
                    item for item in playlist if (item.get("stationuuid") or item.get("url")) != uid
                ]
            else:
                playlist.append(station)
            save_playlist(playlist)
            refresh_list_ui()

        def update_bottom_buttons_ui():
            # Match the upper tabs: grey when inactive, blue when active.
            normal_bg = ft.Colors.GREY_800
            active_bg = ft.Colors.BLUE_700
            foreground = ft.Colors.WHITE

            rec_bg = active_bg if recorder.is_recording else normal_bg
            play_bg = active_bg if is_playing else normal_bg
            # Keep the recordings shortcut visible at all times.
            # It is blue when at least one saved recording is available.
            try:
                recordings_available = bool(_list_recording_files())
                btn_recordings.visible = True
                _recordings_icon_ctrl.color = foreground
                btn_recordings.style = ft.ButtonStyle(
                    bgcolor=active_bg if recordings_available else normal_bg,
                    color=foreground,
                )
            except (NameError, UnboundLocalError):
                pass
            try:
                timer_active = sleep_timer_task is not None and not sleep_timer_task.done()
                timer_icon_ctrl.color = foreground
                set_button_label(
                    btn_timer, timer_label_ctrl,
                    timer_label_ctrl.value if timer_active else "TIMER",
                    color=foreground,
                )
                btn_timer.style = ft.ButtonStyle(
                    bgcolor=active_bg if timer_active else normal_bg,
                    color=foreground,
                )
            except (NameError, UnboundLocalError):
                pass
            # STOP is highlighted whenever playback is stopped.
            stop_bg = active_bg if not is_playing else normal_bg
            favorite_bg = active_bg if favorite_flash_active else normal_bg

            rec_icon_ctrl.color = foreground
            set_button_label(
                btn_rec,
                rec_label_ctrl,
                "REC ●" if recorder.is_recording else "REC",
                color=foreground,
            )
            btn_rec.style = ft.ButtonStyle(bgcolor=rec_bg, color=foreground)

            play_icon_ctrl.color = foreground
            play_icon_ctrl.name = ft.Icons.PAUSE if is_playing else ft.Icons.PLAY_ARROW
            set_button_label(
                btn_play,
                play_label_ctrl,
                "PAUSE" if is_playing else "PLAY",
                color=foreground,
            )
            btn_play.style = ft.ButtonStyle(bgcolor=play_bg, color=foreground)

            _stop_icon_ctrl.color = foreground
            set_button_label(btn_stop, _stop_label_ctrl, "STOP", color=foreground)
            btn_stop.style = ft.ButtonStyle(bgcolor=stop_bg, color=foreground)

            heart_icon_ctrl.name = (
                ft.Icons.FAVORITE if is_favorite(current_station)
                else ft.Icons.FAVORITE_BORDER
            )
            heart_icon_ctrl.color = foreground
            set_button_label(btn_heart, heart_label_ctrl, "FAVOURITE", color=foreground)
            btn_heart.style = ft.ButtonStyle(bgcolor=favorite_bg, color=foreground)

            try:
                page.update()
            except Exception:
                pass

        async def _rec_blink_loop():
            nonlocal rec_blink_on
            while True:
                await asyncio.sleep(0.5)
                if recorder.is_recording:
                    rec_blink_on = not rec_blink_on
                    update_bottom_buttons_ui()
                else:
                    rec_blink_on = True

        page.run_task(_rec_blink_loop)

        # Keep playback running when the app is hidden/paused. The lifecycle
        # trace helps diagnose Android background restrictions without
        # accidentally stopping the radio when the screen turns off.
        def _on_app_lifecycle_change(e):
            state_name = str(getattr(e, "state", "") or e).upper()
            print(f"APP LIFECYCLE: {state_name}; playing={is_playing}", flush=True)

        try:
            page.on_app_lifecycle_state_change = _on_app_lifecycle_change
        except Exception as exc:
            print(f"Lifecycle callback setup skipped: {type(exc).__name__}: {exc}", flush=True)

        def _fire_player_method(method_name: str, *args):
            if audio_player is None:
                return
            fn = getattr(audio_player, method_name, None)
            if not callable(fn):
                return
            try:
                res = fn(*args)
                if asyncio.iscoroutine(res):
                    async def _bg():
                        try:
                            await asyncio.wait_for(res, timeout=2.0)
                        except Exception:
                            pass
                    page.run_task(_bg)
            except Exception as exc:
                print(f"Audio method {method_name} skipped: {type(exc).__name__}: {exc}", flush=True)

        async def _stop_player_safely(for_switch: bool = False):
            """Stop or pause the backend and wait before changing its source.

            On Android, pause is used for station changes: stop() can emit a
            delayed completed event while the new station is already active.
            A real STOP button still performs a full stop.
            """
            nonlocal ignore_audio_events_until
            if audio_player is None:
                return

            # ExoPlayer must release the previous live MediaSource before a
            # different URL is assigned. A pause can leave the old source
            # attached and some Android devices then remain silent on reuse.
            # Suppress completion/error notifications generated by this
            # intentional replacement; they do not belong to the new station.
            ignore_audio_events_until = time.monotonic() + (4.0 if for_switch else 1.5)
            fn = getattr(audio_player, "stop", None)
            if not callable(fn):
                fn = getattr(audio_player, "pause", None)
            if not callable(fn):
                return

            try:
                result = fn()
                if asyncio.iscoroutine(result):
                    await asyncio.wait_for(result, timeout=5.0)
            except asyncio.TimeoutError:
                print("Audio stop/pause timed out; continuing with guarded restart", flush=True)
            except Exception as exc:
                print(f"Audio stop/pause failed: {type(exc).__name__}: {exc}", flush=True)

        async def _reconnect_stream(expected_token: int):
            nonlocal is_playing, reconnect_attempts
            if not is_playing or current_station is None:
                return
            if expected_token != playback_token:
                return
            if reconnect_attempts >= 2:
                is_playing = False
                now_playing_text.value = f"GStreamer plugin missing / stream error: {current_station['name']}"
                update_bottom_buttons_ui()
                refresh_list_ui()
                return

            reconnect_attempts += 1
            now_playing_text.value = f"Reconnecting ({reconnect_attempts}/2): {current_station['name']}"
            update_bottom_buttons_ui()
            await asyncio.sleep(1.5)
            if expected_token != playback_token or not is_playing or current_station is None:
                return
            await start_playback(current_station, force_restart=True)

        def _attach_audio_state_callback(player):
            if player is None:
                return

            def _on_audio_state_changed(e):
                nonlocal playback_confirmed_token
                # Events from a player that has already been replaced must
                # never affect the currently selected station.
                if player is not audio_player:
                    return
                state_val = str(getattr(e, "state", "") or getattr(e, "data", "")).lower()
                # A PLAYING event confirms that the backend has started the
                # stream. Do not suppress it during the source-switch window;
                # only stale STOP/COMPLETED/ERROR events are ignored there.
                if "playing" in state_val:
                    if playback_request_token == playback_token:
                        playback_confirmed_token = playback_token
                        print(f"Audio stream entered PLAYING state: {state_val}", flush=True)
                    else:
                        print(f"Ignoring PLAYING event before current stream request: {state_val}", flush=True)
                    return
                if time.monotonic() < ignore_audio_events_until:
                    print(f"Ignoring audio state during source switch: {state_val}", flush=True)
                    return
                if is_playing and current_station and any(w in state_val for w in ("completed", "error")):
                    tok = playback_token
                    page.run_task(_reconnect_stream, tok)

            try:
                # flet-audio 1.x names this event on_state_change (singular).
                player.on_state_change = _on_audio_state_changed
            except Exception as exc:
                print(f"Audio state callback setup failed: {type(exc).__name__}: {exc}", flush=True)

        _attach_audio_state_callback(audio_player)

        def _station_identity(item: dict | None) -> str:
            if not item:
                return ""
            return str(item.get("stationuuid") or item.get("url") or "")

        def _get_failover_station_sequence() -> list[dict]:
            """Return stations in the order shown by the currently selected tab."""
            if active_tab == "favorites":
                source = filter_https_stations(favorites)
            else:
                source = []
                key = _station_identity(current_station)
                # Prefer the country folder the playing station belongs to.
                if key:
                    all_lists = list(rb_stations.values()) + [
                        lst for grouped in rb_search_cache.values() for lst in grouped.values()
                    ]
                    for lst in all_lists:
                        if any(_station_identity(item) == key for item in lst):
                            source = list(lst)
                            break
                if not source:
                    for c in rb_countries:
                        if c["code"] in expanded_countries:
                            source.extend(rb_stations.get(c["code"], []))
                if SHOW_CUSTOM_PLAYLISTS and not source:
                    for pl in custom_playlists:
                        source.extend(filter_https_stations(pl.get("stations") or []))
                if not source:
                    source = filter_https_stations(all_stations)
            # Keep playlist order but remove duplicate stream URLs.
            unique = []
            seen = set()
            for item in source:
                key = _station_identity(item)
                if key and key not in seen:
                    seen.add(key)
                    unique.append(item)
            return unique

        async def _check_station_startup(expected_token: int, station_key: str):
            """Move to the next station if Android never reports PLAYING in 7s.

            The backend state is the signal available to the app. It confirms
            that the player entered PLAYING, but cannot measure physical speaker
            volume or detect a stream that deliberately sends silent audio.
            """
            nonlocal playback_token, is_playing, playback_confirmed_token
            await asyncio.sleep(7.0)
            if expected_token != playback_token or not is_playing:
                return
            if playback_confirmed_token == expected_token:
                return

            auto_failover_seen.add(station_key)
            sequence = _get_failover_station_sequence()
            if not sequence:
                return

            current_index = next(
                (i for i, item in enumerate(sequence) if _station_identity(item) == station_key),
                -1,
            )
            next_station = None
            # Search forward in playlist order, wrapping once, but never retry
            # a station already rejected during this automatic scan.
            for offset in range(1, len(sequence) + 1):
                candidate = sequence[(current_index + offset) % len(sequence)]
                candidate_key = _station_identity(candidate)
                if candidate_key and candidate_key not in auto_failover_seen:
                    next_station = candidate
                    break

            print(f"No PLAYING state after 7s: {station_key}; trying next station", flush=True)
            if recorder.is_recording:
                recorder.stop()

            if next_station is None:
                playback_token += 1
                is_playing = False
                is_paused = False
                await _stop_player_safely()
                now_playing_text.value = "No working stations found in this playlist"
                update_bottom_buttons_ui()
                refresh_list_ui()
                return

            now_playing_text.value = f"No signal: {current_station.get('name', '')} — next: {next_station.get('name', '')}"
            update_bottom_buttons_ui()
            refresh_list_ui()
            await start_playback(next_station, automatic=True)

        async def _replace_android_audio_service():
            """Recreate legacy Flet Audio only; Media3 owns its player natively."""
            nonlocal audio_player
            if getattr(audio_player, "is_native_media_session", False):
                return
            old_player = audio_player
            if old_player is None or isinstance(old_player, ExternalAudioPlayer):
                return

            try:
                services = page.services
                if old_player in services:
                    services.remove(old_player)
                audio_player = None
                try:
                    page.update()
                except Exception as exc:
                    print(f"Old audio service removal update failed: {type(exc).__name__}: {exc}", flush=True)

                # Give the platform a moment to dispose the old ExoPlayer
                # before registering the next service.
                await asyncio.sleep(0.25)
                audio_player = build_audio_player(page)
                if audio_player is None:
                    raise RuntimeError("Could not create replacement Android audio service")
                _attach_audio_state_callback(audio_player)
                page.update()
                print("Android audio service recreated for station switch", flush=True)
            except Exception as exc:
                print(f"Android audio service recreation failed: {type(exc).__name__}: {exc}", flush=True)
                if audio_player is None:
                    audio_player = old_player
                    try:
                        if old_player not in page.services:
                            page.services.append(old_player)
                    except Exception:
                        pass

        async def pause_playback():
            """Pause the current stream without clearing its selected station."""
            nonlocal is_playing, is_paused
            if not is_playing or audio_player is None:
                return
            pause_method = getattr(audio_player, "pause", None)
            if not callable(pause_method):
                return
            try:
                result = pause_method()
                if asyncio.iscoroutine(result):
                    await asyncio.wait_for(result, timeout=8.0)
                is_playing = False
                is_paused = True
                now_playing_text.value = f"Paused: {current_station.get('name', '') if current_station else ''}"
            except Exception as exc:
                print(f"Audio pause failed: {type(exc).__name__}: {exc}", flush=True)
            update_bottom_buttons_ui()
            refresh_list_ui()

        async def resume_playback():
            """Resume the selected stream after a pause."""
            nonlocal is_playing, is_paused, playback_token, playback_request_token, playback_confirmed_token
            if not is_paused or audio_player is None or current_station is None:
                return
            play_method = getattr(audio_player, "play", None)
            if not callable(play_method):
                return
            playback_token += 1
            resume_token = playback_token
            playback_request_token = resume_token
            playback_confirmed_token = 0
            is_playing = True
            is_paused = False
            now_playing_text.value = f"Resuming: {current_station.get('name', '')}"
            update_bottom_buttons_ui()
            refresh_list_ui()
            try:
                result = play_method()
                if asyncio.iscoroutine(result):
                    await asyncio.wait_for(result, timeout=20.0)
                if isinstance(audio_player, ExternalAudioPlayer) or getattr(audio_player, "is_native_media_session", False):
                    playback_confirmed_token = resume_token
                print(f"Audio resumed: {current_station.get('name', '')}", flush=True)
            except Exception as exc:
                if resume_token == playback_token:
                    is_playing = False
                    is_paused = True
                    now_playing_text.value = f"Pause: {current_station.get('name', '')}"
                print(f"Audio resume failed: {type(exc).__name__}: {exc}", flush=True)
                update_bottom_buttons_ui()
                refresh_list_ui()

        async def _start_playback_impl(station: dict, force_restart: bool = False, automatic: bool = False):
            nonlocal current_station, is_playing, is_paused, playback_token, reconnect_attempts, audio_player, playback_confirmed_token, playback_request_token
            stream_url = (station.get("url") or "").strip()
            if not is_stream_url(stream_url):
                now_playing_text.value = f"Unsupported stream URL: {station.get('name', '')}"
                update_bottom_buttons_ui()
                return

            previous_key = (current_station or {}).get("stationuuid") or (current_station or {}).get("url")
            new_key = station.get("stationuuid") or stream_url
            same_station = previous_key == new_key

            # Повторное нажатие на текущую станцию переключает паузу/воспроизведение.
            if same_station and not force_restart:
                if is_playing:
                    await pause_playback()
                    return
                if is_paused:
                    await resume_playback()
                    return

            if not automatic:
                auto_failover_seen.clear()

            # Advance the request generation BEFORE waiting for the lock.
            # This immediately invalidates a previous request even if its
            # play() call is still awaiting the Android player.
            playback_token += 1
            my_token = playback_token

            async with playback_lock:
                if my_token != playback_token:
                    return
                if not force_restart:
                    reconnect_attempts = 0

                if recorder.is_recording and not same_station:
                    recorder.stop()

                current_station = station
                is_playing = True
                is_paused = False
                playback_confirmed_token = 0
                playback_request_token = 0
                now_playing_text.value = f"Connecting: {station['name']}"
                update_bottom_buttons_ui()
                refresh_list_ui()

                if audio_player is None:
                    is_playing = False
                    is_paused = False
                    now_playing_text.value = "Audio engine unavailable"
                    update_bottom_buttons_ui()
                    return

                try:
                    # Fully release the previous live source before loading
                    # the next station. Delayed stop events are suppressed by
                    # _stop_player_safely() during the replacement window.
                    await _stop_player_safely(for_switch=True)
                    if my_token != playback_token:
                        return

                    # On Android, do not reuse the same ExoPlayer service for
                    # a different live stream. Dispose it and create a fresh
                    # service so the previous MediaSource/audio session cannot
                    # leave the next station silent.
                    if previous_key and (not same_station or force_restart):
                        await _replace_android_audio_service()
                        if my_token != playback_token:
                            return
                    if audio_player is None:
                        raise RuntimeError("Audio service is unavailable after restart")

                    audio_player.src = stream_url
                    if getattr(audio_player, "is_native_media_session", False):
                        audio_player.title = str(station.get("name") or "RADIO-WORLD-FREE")
                        audio_player.country = str(station.get("country") or "").strip().title()
                    try:
                        audio_player.update()
                    except Exception:
                        pass

                    # A newer station may have been selected while the
                    # backend was updating. Never let this stale request play.
                    if my_token != playback_token:
                        return

                    # flet-audio 1.x play() is asynchronous. Await it here so
                    # Android playback errors are not silently swallowed by a
                    # detached background task.
                    play_method = getattr(audio_player, "play", None)
                    if not callable(play_method):
                        raise RuntimeError("Audio backend has no play() method")
                    playback_request_token = my_token
                    play_result = play_method()
                    # Native desktop subprocesses report successful launch
                    # synchronously. Android/Flet must report PLAYING within
                    # seven seconds or the startup monitor advances the list.
                    if isinstance(audio_player, ExternalAudioPlayer) or getattr(audio_player, "is_native_media_session", False):
                        playback_confirmed_token = my_token
                    else:
                        page.run_task(_check_station_startup, my_token, _station_identity(station))
                    if asyncio.iscoroutine(play_result):
                        await asyncio.wait_for(play_result, timeout=20.0)
                    print(f"Audio play command accepted: {station.get('name', '')}", flush=True)
                except Exception as exc:
                    if my_token == playback_token:
                        # Keep the attempt active until its seven-second
                        # startup monitor advances to the next station.
                        now_playing_text.value = f"Connecting / no signal: {station['name']}"
                        update_bottom_buttons_ui()
                    print(f"Audio playback failed: {type(exc).__name__}: {exc}", flush=True)

        async def start_playback(station: dict, force_restart: bool = False, automatic: bool = False):
            """Crash-proof entry point: a bad station only shows a message."""
            nonlocal is_playing, is_paused
            try:
                await _start_playback_impl(station, force_restart, automatic)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"start_playback failed: {type(exc).__name__}: {exc}", flush=True)
                try:
                    is_playing = False
                    is_paused = False
                    name = str((station or {}).get("name") or "station")
                    now_playing_text.value = f"Cannot play: {name}"
                    update_bottom_buttons_ui()
                    page.update()
                except Exception:
                    pass

        async def stop_playback():
            nonlocal is_playing, is_paused, playback_token, reconnect_attempts
            # A manual STOP cancels any pending sleep timer.
            if sleep_timer_task is not None and sleep_timer_task is not asyncio.current_task():
                _cancel_sleep_timer()
            # Invalidate an in-flight start immediately, before waiting for
            # the playback lock.
            playback_token += 1
            stop_token = playback_token
            async with playback_lock:
                if stop_token != playback_token:
                    return
                reconnect_attempts = 0
                is_playing = False
                is_paused = False
                if recorder.is_recording:
                    recorder.stop()

                await _stop_player_safely()
                now_playing_text.value = "no play"
                update_bottom_buttons_ui()
                refresh_list_ui()

        no_internet_dialog_holder: dict = {"dlg": None}

        def show_no_internet_dialog():
            """Small dark "no internet" dialog with an OK button; app stays usable."""
            dlg = no_internet_dialog_holder["dlg"]
            if dlg is not None and dlg.open:
                return
            now = time.monotonic()
            if now - no_internet_dialog_holder.get("shown_at", -100.0) < 3.0:
                return  # e.g. monitor and player error fired together
            no_internet_dialog_holder["shown_at"] = now

            def _close(_ev=None):
                dlg.open = False
                page.update()

            if dlg is None:
                dlg = ft.AlertDialog(
                    modal=True,
                    bgcolor=ft.Colors.GREY_900,
                    title=ft.Text("No internet", weight=ft.FontWeight.BOLD, size=16),
                    content=ft.Text(
                        "Please connect to the internet to listen to the radio.\n"
                        "Saved recordings (RECORDINGS) work without internet.",
                        size=13,
                    ),
                    actions=[ft.TextButton("OK", on_click=_close)],
                    actions_alignment=ft.MainAxisAlignment.END,
                )
                no_internet_dialog_holder["dlg"] = dlg
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        async def _internet_available_for(station: dict | None) -> bool:
            try:
                return await asyncio.to_thread(
                    has_internet_connection, station_host_port(station)
                )
            except Exception as exc:
                print(f"Internet check failed: {type(exc).__name__}: {exc}", flush=True)
                return True  # when in doubt, let playback try

        async def play_station_checked(station: dict, force_restart: bool = False):
            """User-started playback: without internet show a dialog instead of
            starting the native player (which would report an error)."""
            try:
                same = bool(current_station) and _station_identity(station) == _station_identity(current_station)
                # Pausing a stream that is already playing needs no network.
                if not (same and is_playing and not force_restart):
                    if not await _internet_available_for(station):
                        show_no_internet_dialog()
                        return
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                print(f"Pre-play check failed: {type(exc).__name__}: {exc}", flush=True)
            await start_playback(station, force_restart=force_restart)

        def _get_skip_sequence() -> list[dict]:
            """Stations that NEXT/PREVIOUS cycle through (same order as the list)."""
            sequence = _get_failover_station_sequence()
            key = _station_identity(current_station)
            if key and not any(_station_identity(item) == key for item in sequence):
                # The playing station is not in the visible tab: try favourites.
                fav_sequence = filter_https_stations(favorites)
                if any(_station_identity(item) == key for item in fav_sequence):
                    return fav_sequence
            return sequence

        native_retry: dict = {"count": 0, "last": 0.0, "busy": False}
        NATIVE_RETRY_MAX = 6

        async def _handle_native_playback_error():
            """The Android player lost the stream: reconnect automatically.

            Live streams drop all the time (weak signal, Wi-Fi <-> mobile
            switch, server restart). Instead of stopping for good, retry the
            same station several times, waiting for the internet if needed.
            """
            if current_station is None or not is_playing or native_retry["busy"]:
                return
            station = current_station
            name = str(station.get("name") or "station")
            token = playback_token
            now = time.monotonic()
            # A stream that worked for a while gets a fresh set of attempts.
            if now - native_retry["last"] > 90:
                native_retry["count"] = 0
            native_retry["busy"] = True
            try:
                while native_retry["count"] < NATIVE_RETRY_MAX:
                    native_retry["count"] += 1
                    native_retry["last"] = time.monotonic()
                    attempt = native_retry["count"]
                    now_playing_text.value = f"Reconnecting ({attempt}/{NATIVE_RETRY_MAX}): {name}"
                    try:
                        update_bottom_buttons_ui()
                        page.update()
                    except Exception:
                        pass
                    await asyncio.sleep(min(2 * attempt, 10))
                    if token != playback_token or not is_playing:
                        return  # user stopped or changed the station
                    # No internet right now: wait (up to ~2 min) until it is back.
                    waited = 0
                    while waited < 120 and not await _internet_available_for(station):
                        await asyncio.sleep(3)
                        waited += 3
                        if token != playback_token or not is_playing:
                            return
                    native_retry["last"] = time.monotonic()
                    await start_playback(station, force_restart=True, automatic=True)
                    # Give the new connection a moment; a new error event
                    # arriving later calls this handler again.
                    return
                # All attempts used up.
                try:
                    await stop_playback()
                except Exception as exc:
                    print(f"Stop after playback error failed: {type(exc).__name__}: {exc}", flush=True)
                online = await _internet_available_for(station)
                now_playing_text.value = f"Station unavailable: {name}" if online else "no play"
                try:
                    update_bottom_buttons_ui()
                    page.update()
                except Exception:
                    pass
            finally:
                native_retry["busy"] = False

        async def _on_media_command(command: str):
            """Events from the Android service: next/previous buttons and errors."""
            try:
                if command == "error":
                    await _handle_native_playback_error()
                    return
                if command == "toggle":
                    # PLAY/PAUSE button of the home screen widget.
                    await on_play_clicked(None)
                    return
                await _skip_station(command)
            except Exception as exc:
                # A broken station must never take the app down.
                print(f"Media command '{command}' failed: {type(exc).__name__}: {exc}", flush=True)

        async def _skip_station(command: str):
            """NEXT / PREVIOUS buttons of the Android notification shade."""
            if command not in ("next", "previous"):
                return
            sequence = _get_skip_sequence()
            if not sequence:
                return
            step = 1 if command == "next" else -1
            key = _station_identity(current_station)
            index = next(
                (i for i, item in enumerate(sequence) if _station_identity(item) == key),
                None,
            )
            if index is None:
                target = sequence[0] if step > 0 else sequence[-1]
            elif len(sequence) < 2:
                return
            else:
                target = sequence[(index + step) % len(sequence)]
            await play_station_checked(target)

        if getattr(audio_player, "is_native_media_session", False):
            audio_player.on_media_command = _on_media_command

        async def on_play_clicked(_e):
            first_pl_station = None
            for pl in (custom_playlists if SHOW_CUSTOM_PLAYLISTS else []):
                sts = pl.get("stations") or []
                if sts:
                    first_pl_station = sts[0]
                    break
            if current_station:
                if is_playing:
                    await pause_playback()
                elif is_paused:
                    if not await _internet_available_for(current_station):
                        show_no_internet_dialog()
                        return
                    await resume_playback()
                else:
                    await play_station_checked(current_station, force_restart=True)
            elif first_pl_station:
                await play_station_checked(first_pl_station)
            elif next((lst[0] for lst in rb_stations.values() if lst), None):
                await play_station_checked(next(lst[0] for lst in rb_stations.values() if lst))
            elif all_stations:
                await play_station_checked(all_stations[0])
            else:
                page.update()

        async def on_stop_clicked(_e):
            await stop_playback()

        def on_rec_clicked(_e):
            nonlocal rec_blink_on
            if recorder.is_recording:
                recorder.stop()
                rec_blink_on = True
                update_bottom_buttons_ui()
                return

            if not current_station or not is_playing:
                page.update()
                return

            async def _refresh_rec_ui():
                update_bottom_buttons_ui()

            def _on_rec_status(_msg: str):
                page.run_task(_refresh_rec_ui)

            rec_blink_on = True
            recorder.start(
                stream_url=current_station["url"],
                station_name=current_station["name"],
                on_status=_on_rec_status,
            )
            update_bottom_buttons_ui()

        def _list_recording_files() -> list[Path]:
            """Return completed MP3 recordings from the app-private recordings folder."""
            try:
                rec_dir = get_recordings_dir()
                return sorted(
                    (
                        item for item in rec_dir.iterdir()
                        if item.is_file()
                        and item.suffix.lower() == ".mp3"
                        and item.stat().st_size > 0
                    ),
                    key=lambda item: item.stat().st_mtime,
                    reverse=True,
                )
            except Exception as exc:
                print(f"REC: cannot list recordings: {type(exc).__name__}: {exc}", flush=True)
                return []

        async def _play_recording(path: Path):
            """Play a saved recording through the app's existing audio backend."""
            nonlocal is_playing
            if not path.exists() or not path.is_file():
                now_playing_text.value = "Recording file not found"
                page.update()
                return
            try:
                # Stop live radio first; saved-file playback is independent of
                # the live station state and must not trigger stream reconnects.
                await _stop_player_safely()
                is_playing = False
                audio_player.src = path.resolve().as_uri()
                if getattr(audio_player, "is_native_media_session", False):
                    audio_player.title = path.name
                    audio_player.country = "Recording"
                audio_player.update()
                play_result = audio_player.play()
                if asyncio.iscoroutine(play_result):
                    await play_result
                now_playing_text.value = f"Playing recording: {path.name}"
                update_bottom_buttons_ui()
            except Exception as exc:
                now_playing_text.value = f"Cannot play recording: {exc}"
                print(f"REC playback error: {type(exc).__name__}: {exc}", flush=True)
                page.update()

        # Native Android/iOS/desktop share sheet for sending an MP3 or saving it
        # to another app/location.
        share_service = ft.Share()

        async def _share_recording(path: Path):
            try:
                if not path.exists() or not path.is_file():
                    now_playing_text.value = "Recording file not found"
                    page.update()
                    return
                result = await share_service.share_files(
                    [ft.ShareFile.from_path(str(path.resolve()))],
                    title=path.name,
                    subject=path.name,
                    text="Radio recording",
                )
                print(
                    f"REC share: {path.name}, status={getattr(result, 'status', 'unknown')}",
                    flush=True,
                )
            except Exception as exc:
                now_playing_text.value = f"Cannot share recording: {exc}"
                print(f"REC share error: {type(exc).__name__}: {exc}", flush=True)
                page.update()

        def open_recordings_dialog(_e=None):
            recording_rows = []
            dlg = None

            def close_recordings_dialog(_ev=None):
                dlg.open = False
                page.update()

            def refresh_recording_rows():
                recording_rows.clear()
                files = _list_recording_files()
                for recording in files:
                    try:
                        size_mb = recording.stat().st_size / (1024 * 1024)
                        subtitle = f"{size_mb:.1f} MB"
                    except Exception:
                        subtitle = "MP3 audio"

                    def ask_delete(_ev=None, path=recording):
                        def close_confirm(_ev=None):
                            confirm_dlg.open = False
                            page.update()

                        def delete_file(_ev=None):
                            try:
                                if path.exists():
                                    path.unlink()
                                confirm_dlg.open = False
                                refresh_recording_rows()
                                update_bottom_buttons_ui()
                                page.update()
                            except Exception as exc:
                                confirm_dlg.open = False
                                now_playing_text.value = f"Cannot delete recording: {exc}"
                                print(
                                    f"REC delete error: {type(exc).__name__}: {exc}",
                                    flush=True,
                                )
                                page.update()

                        confirm_dlg = ft.AlertDialog(
                            modal=True,
                            title=ft.Text("DELETE RECORDING?"),
                            content=ft.Text(f"Delete {path.name}? This cannot be undone."),
                            actions=[
                                ft.TextButton("CANCEL", on_click=close_confirm),
                                ft.TextButton("DELETE", on_click=delete_file),
                            ],
                            actions_alignment=ft.MainAxisAlignment.END,
                        )
                        if confirm_dlg not in page.overlay:
                            page.overlay.append(confirm_dlg)
                        confirm_dlg.open = True
                        page.update()

                    def share_file(_ev=None, path=recording):
                        page.run_task(_share_recording, path)

                    def play_file(_ev=None, path=recording):
                        close_recordings_dialog()
                        page.run_task(_play_recording, path)

                    recording_rows.append(
                        ft.Container(
                            padding=make_padding(4, 5, 4, 5),
                            content=ft.Row(
                                spacing=4,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.IconButton(
                                        icon=ft.Icons.CLOSE,
                                        icon_color=ft.Colors.RED_300,
                                        icon_size=19,
                                        tooltip="Delete recording",
                                        on_click=ask_delete,
                                        width=36,
                                        height=40,
                                        padding=0,
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.UPLOAD,
                                        icon_color=ft.Colors.BLUE_300,
                                        icon_size=19,
                                        tooltip="Share / save recording",
                                        on_click=share_file,
                                        width=36,
                                        height=40,
                                        padding=0,
                                    ),
                                    ft.Icon(
                                        ft.Icons.MUSIC_NOTE,
                                        color=ft.Colors.BLUE_300,
                                        size=18,
                                    ),
                                    ft.Column(
                                        expand=True,
                                        spacing=2,
                                        tight=True,
                                        alignment=ft.MainAxisAlignment.CENTER,
                                        controls=[
                                            ft.Text(
                                                recording.name,
                                                size=13,
                                                max_lines=1,
                                                overflow=ft.TextOverflow.ELLIPSIS,
                                                no_wrap=True,
                                            ),
                                            ft.Text(
                                                subtitle,
                                                size=11,
                                                color=ft.Colors.GREY_400,
                                                max_lines=1,
                                            ),
                                        ],
                                    ),
                                    ft.IconButton(
                                        icon=ft.Icons.PLAY_ARROW,
                                        tooltip="Play recording",
                                        on_click=play_file,
                                        width=36,
                                        height=40,
                                        padding=0,
                                    ),
                                ],
                            ),
                        )
                    )

                if not recording_rows:
                    recording_rows.append(
                        ft.Container(
                            padding=make_padding(16, 16, 16, 16),
                            content=ft.Text(
                                "No saved recordings yet.",
                                color=ft.Colors.GREY_400,
                                size=13,
                            ),
                        )
                    )
                if dlg is not None:
                    dlg.content.content.controls = recording_rows
                    page.update()

            refresh_recording_rows()
            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("MY RECORDINGS", weight=ft.FontWeight.BOLD, size=16),
                content=ft.Container(
                    width=340,
                    content=ft.Column(
                        tight=True,
                        spacing=2,
                        scroll=ft.ScrollMode.AUTO,
                        controls=recording_rows,
                    ),
                ),
                actions=[ft.TextButton("CLOSE", on_click=close_recordings_dialog)],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        def _format_sleep_timer(seconds_left: int) -> str:
            seconds_left = max(0, int(seconds_left))
            minutes, seconds = divmod(seconds_left, 60)
            hours, minutes = divmod(minutes, 60)
            if hours:
                return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            return f"{minutes:02d}:{seconds:02d}"

        def _cancel_sleep_timer():
            nonlocal sleep_timer_task, sleep_timer_deadline, sleep_timer_token
            sleep_timer_token += 1
            task = sleep_timer_task
            sleep_timer_task = None
            sleep_timer_deadline = None
            if task is not None and not task.done():
                task.cancel()
            try:
                set_button_label(btn_timer, timer_label_ctrl, "TIMER", color=ft.Colors.WHITE)
                btn_timer.style = ft.ButtonStyle(bgcolor=ft.Colors.GREY_800, color=ft.Colors.WHITE)
                page.update()
            except (NameError, UnboundLocalError):
                pass

        async def _sleep_timer_worker(token: int, duration_seconds: int):
            nonlocal sleep_timer_task, sleep_timer_deadline
            try:
                deadline = time.monotonic() + duration_seconds
                sleep_timer_deadline = deadline
                while token == sleep_timer_token:
                    remaining = max(0, int(deadline - time.monotonic() + 0.999))
                    if remaining <= 0:
                        break
                    set_button_label(
                        btn_timer, timer_label_ctrl,
                        _format_sleep_timer(remaining), color=ft.Colors.WHITE,
                    )
                    page.update()
                    await asyncio.sleep(min(1, remaining))
                if token == sleep_timer_token:
                    # Clear timer state before stopping playback so the STOP
                    # handler does not cancel this very task.
                    sleep_timer_task = None
                    sleep_timer_deadline = None
                    set_button_label(btn_timer, timer_label_ctrl, "TIMER", color=ft.Colors.WHITE)
                    btn_timer.style = ft.ButtonStyle(bgcolor=ft.Colors.GREY_800, color=ft.Colors.WHITE)
                    await stop_playback()
            except asyncio.CancelledError:
                return
            except Exception as exc:
                print(f"Sleep timer failed: {type(exc).__name__}: {exc}", flush=True)
                _cancel_sleep_timer()

        def _start_sleep_timer(minutes: int):
            nonlocal sleep_timer_task, sleep_timer_deadline, sleep_timer_token
            _cancel_sleep_timer()
            sleep_timer_token += 1
            token = sleep_timer_token
            seconds = minutes * 60
            sleep_timer_task = page.run_task(_sleep_timer_worker, token, seconds)
            sleep_timer_deadline = time.monotonic() + seconds
            set_button_label(
                btn_timer, timer_label_ctrl,
                _format_sleep_timer(seconds), color=ft.Colors.WHITE,
            )
            btn_timer.style = ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE)
            page.update()

        def open_sleep_timer_dialog(_e=None):
            # Native iOS-style duration wheel: hours + minutes.
            # CupertinoTimerPicker reports the selected duration in seconds.
            selected_duration_seconds = 30 * 60
            selected_duration_text = ft.Text(
                "30 minutes",
                size=14,
                color=ft.Colors.GREY_400,
                text_align=ft.TextAlign.CENTER,
            )

            def on_timer_picker_change(e):
                nonlocal selected_duration_seconds
                try:
                    selected_duration_seconds = int(float(e.data))
                except (TypeError, ValueError):
                    selected_duration_seconds = int(float(timer_picker.value))
                hours, remainder = divmod(selected_duration_seconds, 3600)
                minutes = remainder // 60
                selected_duration_text.value = (
                    f"{hours} h {minutes} min"
                    if hours
                    else f"{minutes} minute" + ("" if minutes == 1 else "s")
                )
                page.update()

            timer_picker = ft.CupertinoTimerPicker(
                value=selected_duration_seconds,
                mode=ft.CupertinoTimerPickerMode.HOUR_MINUTE,
                minute_interval=1,
                on_change=on_timer_picker_change,
            )

            def close_timer_dialog(_ev=None):
                dlg.open = False
                page.update()

            def start_timer(_ev=None):
                minutes = selected_duration_seconds // 60
                if minutes < 1:
                    selected_duration_text.value = "Choose a time greater than zero"
                    page.update()
                    return
                close_timer_dialog()
                _start_sleep_timer(minutes)

            def cancel_timer(_ev=None):
                _cancel_sleep_timer()
                close_timer_dialog()

            dlg = ft.AlertDialog(
                modal=True,
                title=ft.Text("SLEEP TIMER", weight=ft.FontWeight.BOLD, size=16),
                content=ft.Column(
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Text("Stop playback in:"),
                        timer_picker,
                        selected_duration_text,
                    ],
                ),
                actions=[
                    ft.TextButton("CANCEL TIMER", on_click=cancel_timer),
                    ft.TextButton("CLOSE", on_click=close_timer_dialog),
                    ft.TextButton("START", on_click=start_timer),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        def on_heart_clicked(_e):
            if not current_station or not is_playing:
                page.update()
                return

            toggle_favorite_station(current_station)

        def toggle_playlist_expand(pl_id: str):
            if pl_id in expanded_playlists:
                expanded_playlists.remove(pl_id)
            else:
                expanded_playlists.add(pl_id)
            refresh_list_ui()

        async def load_station_logo_into_container(container: ft.Container, logo_url: str):
            try:
                logo_data = await asyncio.to_thread(load_station_logo_base64, logo_url)
                if logo_data:
                    container.content = ft.Image(
                        src_base64=logo_data,
                        width=38,
                        height=38,
                        fit=get_contain_fit(),
                        border_radius=make_radius(6),
                    )
                    page.update()
            except Exception as exc:
                print(f"Station logo display failed: {exc}", flush=True)

        async def animate_station_equalizer():
            """Animate the white equalizer bars on the active station row."""
            phases = [0, 2, 4, 1]
            heights = [5, 10, 15, 8]
            step = 0
            while True:
                await asyncio.sleep(0.14)
                if not is_playing or not equalizer_bars:
                    continue
                for index, bar in enumerate(equalizer_bars):
                    # Different phase offsets create a flowing equalizer effect.
                    bar.height = heights[(step + phases[index]) % len(heights)]
                step = (step + 1) % len(heights)
                try:
                    page.update()
                except Exception:
                    # The page may be closing while the background task wakes.
                    return

        def make_station_tile(st: dict) -> ft.ListTile:
            nonlocal equalizer_animation_started
            selected = (
                current_station is not None
                and (current_station.get("stationuuid") or current_station.get("url"))
                == (st.get("stationuuid") or st.get("url"))
                and (is_playing or is_paused)
            )
            fav_flag = is_favorite(st)
            logo_url = str(st.get("favicon") or "").strip()
            logo_path = ""
            if logo_url.startswith(("https://", "http://")):
                # Flutter decodes common web image formats. Skip ICO/SVG and
                # malformed extensions, which otherwise produce "Invalid image data".
                clean_logo_url = logo_url.split("?", 1)[0].split("#", 1)[0].lower()
                known_image = clean_logo_url.endswith(
                    (".png", ".jpg", ".jpeg", ".webp", ".gif")
                )
                no_extension = not re.search(r"\.[a-z0-9]{2,5}$", clean_logo_url.rsplit("/", 1)[-1])
                if known_image or no_extension:
                    logo_path = logo_url
            if logo_path:
                leading = ft.Container(
                    width=38,
                    height=38,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(ft.Icons.RADIO, size=24),
                )
                page.run_task(load_station_logo_into_container, leading, logo_path)
            else:
                leading = ft.Icon(ft.Icons.RADIO, size=24)

            if selected:
                equalizer_bars[:] = [
                    ft.Container(
                        width=3,
                        height=height,
                        bgcolor=ft.Colors.WHITE,
                        border_radius=2,
                        alignment=ft.Alignment.BOTTOM_CENTER,
                    )
                    for height in (5, 10, 15, 8)
                ]
                leading = ft.Container(
                    width=38,
                    height=38,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Row(
                        controls=equalizer_bars,
                        spacing=3,
                        tight=True,
                        vertical_alignment=ft.CrossAxisAlignment.END,
                    ),
                )
                if not equalizer_animation_started:
                    equalizer_animation_started = True
                    page.run_task(animate_station_equalizer)

            meta_parts = [p for p in [st.get("codec"), f"{st['bitrate']}k" if st.get("bitrate") else ""] if p]
            title_text = ft.Text(
                st["name"],
                size=14,
                weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL,
                color=ft.Colors.WHITE if selected else None,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            )
            trailing_row = ft.Row(
                tight=True,
                spacing=2,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.FAVORITE if fav_flag else ft.Icons.FAVORITE_BORDER,
                        icon_size=18,
                        icon_color=ft.Colors.RED_400 if fav_flag else ft.Colors.GREY_400,
                        tooltip="Remove from favourite" if fav_flag else "Add to favourite",
                        on_click=lambda _ev, item=st: toggle_favorite_station(item),
                    ),
                    ft.Icon(
                        (ft.Icons.PAUSE if is_playing else ft.Icons.PLAY_ARROW) if selected else ft.Icons.PLAY_ARROW,
                        size=18,
                        color=ft.Colors.WHITE if selected else ft.Colors.GREY_400,
                    ),
                ],
            )
            station_tile = ft.ListTile(
                dense=True,
                content_padding=make_padding(20, 2, 4, 2),
                leading=leading,
                title=title_text,
                subtitle=ft.Text(
                    " • ".join(meta_parts) or "HTTP(S) stream",
                    size=11,
                    color=ft.Colors.WHITE if selected else ft.Colors.GREY_400,
                ),
                trailing=trailing_row,
                on_click=lambda _ev, item=st: page.run_task(play_station_checked, item),
            )
            # Highlight the complete currently playing station row like the
            # active PLAYLISTS tab, keeping selected-row text readable.
            return ft.Container(
                bgcolor=ft.Colors.BLUE_700 if selected else None,
                border_radius=6,
                content=station_tile,
            )

        def _rb_info_row(text: str, retry=None, busy: bool = False) -> ft.Container:
            controls: list = []
            if busy:
                controls.append(ft.ProgressRing(width=16, height=16, stroke_width=2))
            controls.append(ft.Text(text, size=12, color=ft.Colors.GREY_400))
            if retry is not None:
                controls.append(ft.TextButton("RETRY", on_click=retry))
            return ft.Container(
                padding=make_padding(16, 10, 16, 10),
                content=ft.Row(spacing=10, controls=controls),
            )

        HOLD_TOTAL_SECONDS = 3.0
        LONG_PRESS_NATIVE_SECONDS = 0.5   # Flutter fires long-press after ~0.5 s

        def _country_header(c: dict, is_open: bool) -> ft.Control:
            is_pinned = c["code"] in pinned_countries
            cache_key = (c["code"], is_open, c["count"], is_pinned)
            cached = country_header_cache.get(cache_key)
            if cached is not None:
                return cached
            flag = iso2_to_flag(c["code"])
            left_controls: list = []
            if is_pinned:
                left_controls.append(ft.Icon(ft.Icons.LOCK, size=16, color=ft.Colors.AMBER_400))
            left_controls.append(
                ft.Icon(
                    ft.Icons.EXPAND_MORE if is_open else ft.Icons.CHEVRON_RIGHT,
                    size=20,
                )
            )
            left_controls.append(
                ft.Text(f"{flag} {c['name']}".strip(), weight=ft.FontWeight.BOLD, size=14)
            )
            # Colour that grows from left to right while the header is held.
            fill = ft.Container(
                width=0,
                left=0,
                top=0,
                bottom=0,
                bgcolor=ft.Colors.with_opacity(0.6, ft.Colors.BLUE_700),
                # Must always be set: with animate=None Flet draws a plain
                # container, and switching later would jump without animation.
                animate=ft.Animation(1, ft.AnimationCurve.LINEAR),
            )
            country_fills.setdefault(c["code"], []).append(fill)
            menu_label = ft.Container(
                left=0,
                right=0,
                top=0,
                bottom=0,
                alignment=ft.Alignment(0, 0),
                opacity=0,
                animate_opacity=ft.Animation(250, ft.AnimationCurve.EASE_IN_OUT),
                content=ft.Text("MENU", weight=ft.FontWeight.BOLD, size=15, color=ft.Colors.WHITE),
            )
            country_menu_labels.setdefault(c["code"], []).append(menu_label)
            header = ft.GestureDetector(
                on_tap=lambda _ev, code=c["code"]: toggle_country_expand(code),
                on_long_press_start=lambda _ev, code=c["code"]: _country_hold_start(code),
                on_long_press_end=lambda _ev: _country_hold_end(),
                on_long_press_cancel=lambda _ev: _country_hold_end(),
                content=ft.Container(
                    bgcolor=ft.Colors.with_opacity(0.08, ft.Colors.WHITE),
                    border_radius=make_radius(8),
                    clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    content=ft.Stack(
                        controls=[
                            fill,
                            ft.Container(
                                padding=make_padding(12, 10, 12, 10),
                                content=ft.Row(
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    controls=[
                                        ft.Row(spacing=8, controls=left_controls),
                                        ft.Text(str(c["count"]), size=13, color=ft.Colors.GREY_400),
                                    ],
                                ),
                            ),
                            menu_label,
                        ],
                    ),
                ),
            )
            country_header_cache[cache_key] = header
            return header

        # ---- hold a country for 3 seconds -> menu ----
        def _set_country_fill(code: str, mode: str):
            """mode: "fill" (grow over the hold time), "back" (quick shrink), "reset" (instant)."""
            for fill in country_fills.get(code, []):
                if mode == "fill":
                    fill.animate = ft.Animation(
                        int((HOLD_TOTAL_SECONDS - LONG_PRESS_NATIVE_SECONDS) * 1000),
                        ft.AnimationCurve.LINEAR,
                    )
                    fill.width = float(page.width or 400)
                elif mode == "back":
                    fill.animate = ft.Animation(150, ft.AnimationCurve.EASE_OUT)
                    fill.width = 0
                else:  # instant reset, animation stays enabled (1 ms)
                    fill.animate = ft.Animation(1, ft.AnimationCurve.LINEAR)
                    fill.width = 0

        def _set_country_menu_label(code: str, visible: bool):
            for label in country_menu_labels.get(code, []):
                label.opacity = 1.0 if visible else 0.0

        async def _country_menu_blink(code: str, token: int):
            """Blink the word MENU on the held country until released/opened."""
            visible = True
            while hold_state["token"] == token:
                for label in country_menu_labels.get(code, []):
                    label.opacity = 1.0 if visible else 0.15
                try:
                    page.update()
                except Exception:
                    pass
                visible = not visible
                await asyncio.sleep(0.45)

        async def _country_hold_timer(code: str, token: int):
            await asyncio.sleep(HOLD_TOTAL_SECONDS - LONG_PRESS_NATIVE_SECONDS)
            if hold_state["token"] != token:
                return                      # finger was lifted earlier
            hold_state["token"] += 1        # consume: menu opens once
            _set_country_fill(code, "reset")
            _set_country_menu_label(code, False)
            open_country_menu(code)

        def _country_hold_start(code: str):
            hold_state["token"] += 1
            hold_state["code"] = code
            _set_country_fill(code, "fill")
            _set_country_menu_label(code, True)
            status_bar.value = "Keep holding to open the country menu…"
            try:
                page.update()
            except Exception:
                pass
            page.run_task(_country_hold_timer, code, hold_state["token"])
            page.run_task(_country_menu_blink, code, hold_state["token"])

        def _country_hold_end():
            hold_state["token"] += 1
            if hold_state.get("code"):
                _set_country_fill(hold_state["code"], "back")
                _set_country_menu_label(hold_state["code"], False)
            status_bar.value = tab_status.get(active_tab, status_bar.value)
            try:
                page.update()
            except Exception:
                pass

        async def _scroll_countries_top():
            try:
                await list_container.scroll_to(offset=0, duration=300)
            except Exception:
                pass

        async def collapse_all_countries():
            """Close every opened country folder and jump to the top of the list."""
            if expanded_countries:
                expanded_countries.clear()
                refresh_list_ui()
                await asyncio.sleep(0.05)  # let the shorter list render first
            await _scroll_countries_top()

        def open_country_menu(code: str):
            country = next((c for c in rb_countries if c["code"] == code), None)
            if country is None:
                return
            is_pinned = code in pinned_countries
            filter_code = country_filter["code"]
            only_this = filter_code == code
            filter_active = filter_code is not None

            def _close(_ev=None):
                dlg.open = False
                page.update()

            def _pin(_ev=None):
                if code not in pinned_countries:
                    pinned_countries.insert(0, code)
                    save_pinned_countries(pinned_countries)
                _close()
                refresh_list_ui()
                page.run_task(_scroll_countries_top)

            def _unpin(_ev=None):
                if code in pinned_countries:
                    pinned_countries.remove(code)
                    save_pinned_countries(pinned_countries)
                _close()
                refresh_list_ui()

            def _only_this(_ev=None):
                country_filter["code"] = code
                expanded_countries.add(code)
                if code not in rb_stations and code not in rb_loading:
                    page.run_task(rb_load_country, code)
                _close()
                refresh_list_ui()
                page.run_task(_scroll_countries_top)

            def _show_all(_ev=None):
                country_filter["code"] = None
                _close()
                refresh_list_ui()

            flag = iso2_to_flag(code)
            dlg = ft.AlertDialog(
                modal=False,
                title=ft.Text(f"{flag} {country['name']}".strip(), weight=ft.FontWeight.BOLD, size=16),
                content=ft.Column(
                    tight=True,
                    spacing=0,
                    controls=[
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.PUSH_PIN),
                            title=ft.Text("Pin"),
                            disabled=is_pinned,
                            on_click=_pin,
                        ),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.PUSH_PIN_OUTLINED),
                            title=ft.Text("Unpin"),
                            disabled=not is_pinned,
                            on_click=_unpin,
                        ),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.FILTER_ALT),
                            title=ft.Text("Show only this country"),
                            disabled=only_this,
                            on_click=_only_this,
                        ),
                        ft.ListTile(
                            leading=ft.Icon(ft.Icons.PUBLIC),
                            title=ft.Text("Show all countries"),
                            disabled=not filter_active,
                            on_click=_show_all,
                        ),
                    ],
                ),
                actions=[ft.TextButton("CLOSE", on_click=_close)],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            if dlg not in page.overlay:
                page.overlay.append(dlg)
            dlg.open = True
            page.update()

        def toggle_country_expand(code: str):
            if code in expanded_countries:
                expanded_countries.discard(code)
            else:
                expanded_countries.add(code)
                if code not in rb_stations and code not in rb_loading:
                    page.run_task(rb_load_country, code)
            refresh_list_ui()

        async def rb_refresh_countries(force: bool = False):
            if rb_state["loading"]:
                return
            rb_state["loading"] = True
            rb_state["error"] = ""
            refresh_list_ui()
            try:
                items = await asyncio.to_thread(rb_fetch_countries)
                rb_countries[:] = items
                country_header_cache.clear()
                country_fills.clear()
                country_menu_labels.clear()
            except Exception as exc:
                print(f"Countries load failed: {type(exc).__name__}: {exc}", flush=True)
                if not rb_countries:
                    rb_state["error"] = "Cannot reach Radio Browser. Check internet."
            finally:
                rb_state["loading"] = False
                refresh_list_ui()

        async def rb_load_country(code: str, more: bool = False):
            if code in rb_loading:
                return
            rb_loading.add(code)
            rb_errors.pop(code, None)
            refresh_list_ui()
            try:
                cache_data, cache_fresh = None, False
                if code not in rb_stations:
                    cache_data, cache_fresh = await asyncio.to_thread(
                        rb_cache_read, rb_country_cache_path(code), RB_STATIONS_TTL
                    )
                    if cache_data and isinstance(cache_data.get("items"), list):
                        rb_stations[code] = filter_https_stations(cache_data["items"])
                        rb_next_offset[code] = int(cache_data.get("next_offset") or len(rb_stations[code]))
                        if cache_data.get("exhausted"):
                            rb_exhausted.add(code)
                        refresh_list_ui()
                need_fetch = more or code not in rb_stations or (cache_data is not None and not cache_fresh)
                if need_fetch:
                    offset = rb_next_offset.get(code, 0) if (more and code in rb_stations) else 0
                    page_items, raw_len = await asyncio.to_thread(rb_fetch_country_page, code, offset)
                    if offset == 0:
                        rb_stations[code] = page_items
                        rb_next_offset[code] = raw_len
                    else:
                        known = {_station_identity(item) for item in rb_stations.get(code, [])}
                        rb_stations.setdefault(code, []).extend(
                            item for item in page_items if _station_identity(item) not in known
                        )
                        rb_next_offset[code] = offset + raw_len
                    if raw_len < RB_PAGE_SIZE:
                        rb_exhausted.add(code)
                    else:
                        rb_exhausted.discard(code)
                    await asyncio.to_thread(
                        rb_cache_write,
                        rb_country_cache_path(code),
                        {
                            "items": rb_stations[code],
                            "next_offset": rb_next_offset.get(code, 0),
                            "exhausted": code in rb_exhausted,
                        },
                    )
            except Exception as exc:
                print(f"Country {code} load failed: {type(exc).__name__}: {exc}", flush=True)
                if more or not rb_stations.get(code):
                    rb_errors[code] = "Cannot load stations. Check internet."
            finally:
                rb_loading.discard(code)
                refresh_list_ui()

        async def rb_force_refresh():
            """Refresh button: re-download countries and open folders."""
            for code in list(rb_stations.keys()):
                if code not in expanded_countries:
                    rb_stations.pop(code, None)
                    rb_next_offset.pop(code, None)
                    rb_exhausted.discard(code)
            await rb_refresh_countries(True)
            for code in list(expanded_countries):
                page.run_task(rb_load_country, code)

        async def _run_global_search(token: int, query: str):
            """Debounced server-side search over every country."""
            await asyncio.sleep(0.5)               # wait until typing pauses
            if token != search_state["token"] or query in rb_search_cache:
                return
            search_state["loading"] = query
            search_state["error"] = ""
            refresh_list_ui()
            try:
                stations = await asyncio.to_thread(rb_search_stations, query)
                grouped: dict[str, list[dict]] = {}
                for st in stations:
                    code = st.get("countrycode") or ""
                    if code:
                        grouped.setdefault(code, []).append(st)
                rb_search_cache[query] = grouped
                while len(rb_search_cache) > 20:   # keep memory small
                    rb_search_cache.pop(next(iter(rb_search_cache)))
            except Exception as exc:
                print(f"Global search failed: {type(exc).__name__}: {exc}", flush=True)
                search_state["error"] = query
            finally:
                if search_state["loading"] == query:
                    search_state["loading"] = ""
                refresh_list_ui()

        def _fill_countries(target, q: str) -> str:
            shown = 0
            total_stations = 0
            if not rb_countries:
                if rb_state["loading"]:
                    target.controls.append(_rb_info_row("Loading countries…", busy=True))
                else:
                    target.controls.append(
                        _rb_info_row(
                            rb_state["error"] or "No countries loaded yet.",
                            retry=lambda _e: page.run_task(rb_refresh_countries, True),
                        )
                    )
                return "Loading countries…" if rb_state["loading"] else "Countries: 0"

            # Pinned countries first (newest pin on top), then the rest A-Z.
            by_code = {c["code"]: c for c in rb_countries}
            pinned_items = [by_code[code] for code in pinned_countries if code in by_code]
            pinned_set = {c["code"] for c in pinned_items}
            ordered_countries = pinned_items + [c for c in rb_countries if c["code"] not in pinned_set]
            search_hits = rb_search_cache.get(q, {}) if (q and len(q) >= 2) else {}
            if q and len(q) >= 2:
                if search_state["loading"] == q:
                    target.controls.append(_rb_info_row("Searching all countries…", busy=True))
                elif search_state["error"] == q:
                    target.controls.append(
                        _rb_info_row(
                            "Search failed. Showing loaded stations only.",
                            retry=lambda _e, qq=q: page.run_task(_run_global_search, search_state["token"], qq),
                        )
                    )
            only_code = country_filter["code"]
            if only_code:
                ordered_countries = [c for c in ordered_countries if c["code"] == only_code]

            for c in ordered_countries:
                code = c["code"]
                loaded = rb_stations.get(code, [])
                name_match = (not q) or (q in c["name"].lower())
                if q:
                    matched = [
                        st for st in loaded
                        if q in f"{st.get('name', '')} {st.get('tags', '')}".lower()
                    ]
                    known = {_station_identity(st) for st in matched}
                    matched += [
                        st for st in search_hits.get(code, [])
                        if _station_identity(st) not in known
                    ]
                else:
                    matched = loaded
                if q and not name_match and not matched:
                    continue
                shown += 1
                is_open = (code in expanded_countries) or bool(q and matched)
                target.controls.append(_country_header(c, is_open))
                if not is_open:
                    continue

                items_to_show = matched
                total_stations += len(items_to_show)
                limit = visible_station_limits.get(code, STATIONS_PER_BATCH)
                for st in items_to_show[:limit]:
                    target.controls.append(make_station_tile(st))

                if code in rb_loading:
                    target.controls.append(_rb_info_row("Loading stations…", busy=True))
                elif code in rb_errors:
                    target.controls.append(
                        _rb_info_row(
                            rb_errors[code],
                            retry=lambda _e, cc=code: page.run_task(
                                rb_load_country, cc, cc in rb_stations
                            ),
                        )
                    )
                else:
                    remaining_local = len(items_to_show) - min(len(items_to_show), limit)
                    more_remote = (not q) and code in rb_stations and code not in rb_exhausted
                    if remaining_local > 0 or more_remote:
                        def _show_more(_ev, cc=code):
                            new_limit = visible_station_limits.get(cc, STATIONS_PER_BATCH) + STATIONS_PER_BATCH
                            visible_station_limits[cc] = new_limit
                            if new_limit > len(rb_stations.get(cc, [])) and cc not in rb_exhausted:
                                page.run_task(rb_load_country, cc, True)
                            refresh_list_ui()

                        label = f"SHOW MORE ({remaining_local})" if remaining_local > 0 else "SHOW MORE"
                        target.controls.append(
                            ft.Container(
                                padding=make_padding(6, 4, 6, 4),
                                content=ft.TextButton(label, on_click=_show_more),
                            )
                        )

            if shown == 0 and not (q and search_state["loading"] == q):
                target.controls.append(
                    ft.Container(
                        content=ft.Text("Nothing found.", color=ft.Colors.GREY_400, size=13),
                        padding=make_padding(16, 16, 16, 16),
                    )
                )
            if only_code:
                only_name = by_code.get(only_code, {}).get("name", only_code)
                return f"Only: {only_name} • stations shown: {total_stations}"
            return f"Countries: {shown} • stations shown: {total_stations}"

        def _fill_list(target, tab) -> str:
            """Fill `target` Column with the rows of `tab`; return the status text."""
            q = (search_field.value or "").strip().lower()
            target.controls.clear()

            if tab == "all":
                status_text = _fill_countries(target, q)
            else:
                fav_filtered = [
                    st
                    for st in favorites
                    if is_stream_url(st.get("url") or "")
                    and (
                        not q
                        or q in f"{st.get('name', '')} {st.get('tags', '')}".lower()
                    )
                ]
                if not fav_filtered:
                    target.controls.append(
                        ft.Container(
                            content=ft.Text(
                                "No favourite stations yet. Play a station and press FAVOURITE below.",
                                color=ft.Colors.GREY_400,
                                size=13,
                            ),
                            padding=make_padding(16, 16, 16, 16),
                        )
                    )
                else:
                    fav_limit = visible_station_limits.get("__favorites__", STATIONS_PER_BATCH)
                    for st in fav_filtered[:fav_limit]:
                        target.controls.append(make_station_tile(st))
                    remaining_favs = len(fav_filtered) - min(len(fav_filtered), fav_limit)
                    if remaining_favs > 0:
                        def _show_more_favorites(_ev):
                            visible_station_limits["__favorites__"] = (
                                visible_station_limits.get("__favorites__", STATIONS_PER_BATCH)
                                + STATIONS_PER_BATCH
                            )
                            refresh_list_ui()

                        target.controls.append(
                            ft.Container(
                                padding=make_padding(6, 4, 6, 4),
                                content=ft.TextButton(
                                    f"SHOW MORE ({remaining_favs})",
                                    on_click=_show_more_favorites,
                                ),
                            )
                        )
                status_text = f"Favourites: {len(fav_filtered)}"

            return status_text

        def refresh_list_ui():
            # Both pages are always filled, so the native pager can show the
            # neighbouring tab while the finger drags (no Python round-trips).
            tab_status["all"] = _fill_list(list_container, "all")
            tab_status["favorites"] = _fill_list(fav_list, "favorites")
            status_bar.value = tab_status.get(active_tab, status_bar.value)
            page.update()

        TAB_ORDER = ["all", "favorites"]

        def _apply_tab_ui(tab_name: str):
            nonlocal active_tab
            active_tab = tab_name
            btn_all_tab.style = ft.ButtonStyle(
                bgcolor=ft.Colors.BLUE_700 if active_tab == "all" else ft.Colors.GREY_800,
                color=ft.Colors.WHITE,
            )
            btn_fav_tab.style = ft.ButtonStyle(
                bgcolor=ft.Colors.BLUE_700 if active_tab == "favorites" else ft.Colors.GREY_800,
                color=ft.Colors.WHITE,
            )
            status_bar.value = tab_status.get(active_tab, status_bar.value)

        def switch_tab(tab_name: str):
            """Button tap: animate the native pager to the requested tab."""
            _apply_tab_ui(tab_name)
            try:
                tabs_pager.selected_index = TAB_ORDER.index(tab_name)
            except ValueError:
                pass
            page.update()

        def _on_pager_change(e):
            """Fired by the native pager after a swipe finished/settled."""
            try:
                idx = int(getattr(e.control, "selected_index", None))
            except (TypeError, ValueError):
                try:
                    idx = int(e.data)
                except (TypeError, ValueError):
                    return
            if 0 <= idx < len(TAB_ORDER):
                _apply_tab_ui(TAB_ORDER[idx])
                page.update()

        tabs_pager = ft.Tabs(
            length=len(TAB_ORDER),
            selected_index=TAB_ORDER.index(active_tab) if active_tab in TAB_ORDER else 0,
            animation_duration=250,
            expand=True,
            on_change=_on_pager_change,
            content=ft.TabBarView(
                expand=True,
                controls=[list_container, fav_list],
            ),
        )

        btn_all_tab = make_primary_button(
            "COUNTRIES",
            on_click=lambda _e: switch_tab("all"),
            style=ft.ButtonStyle(bgcolor=ft.Colors.BLUE_700, color=ft.Colors.WHITE),
            expand=True,
        )
        btn_fav_tab = make_primary_button(
            "FAVOURITE",
            on_click=lambda _e: switch_tab("favorites"),
            style=ft.ButtonStyle(bgcolor=ft.Colors.GREY_800, color=ft.Colors.WHITE),
            expand=True,
        )

        btn_recordings, _recordings_label_ctrl, _recordings_icon_ctrl = make_action_button(
            "RECORDINGS",
            ft.Icons.MUSIC_NOTE,
            on_click=open_recordings_dialog,
            expand=True,
            label_size=9 if android_mode else 11,
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.BLUE_700 if _list_recording_files() else ft.Colors.GREY_800,
                color=ft.Colors.WHITE,
                padding=make_padding(8, 8, 8, 8),
            ),
        )
        btn_recordings.visible = True
        btn_timer, timer_label_ctrl, timer_icon_ctrl = make_action_button(
            "TIMER",
            ft.Icons.TIMER,
            on_click=open_sleep_timer_dialog,
            expand=True,
            label_size=9 if android_mode else 11,
            style=ft.ButtonStyle(
                bgcolor=ft.Colors.GREY_800,
                color=ft.Colors.WHITE,
                padding=make_padding(8, 8, 8, 8),
            ),
        )

        btn_rec, rec_label_ctrl, rec_icon_ctrl = make_action_button(
            "REC",
            ft.Icons.FIBER_MANUAL_RECORD,
            on_click=on_rec_clicked,
            expand=True,
            label_size=9 if android_mode else 11,
        )
        btn_play, play_label_ctrl, play_icon_ctrl = make_action_button(
            "PLAY",
            ft.Icons.PLAY_ARROW,
            on_click=on_play_clicked,
            expand=True,
            label_size=9 if android_mode else 11,
        )
        btn_stop, _stop_label_ctrl, _stop_icon_ctrl = make_action_button(
            "STOP",
            ft.Icons.STOP,
            on_click=on_stop_clicked,
            expand=True,
            label_size=9 if android_mode else 11,
        )
        btn_heart, heart_label_ctrl, heart_icon_ctrl = make_action_button(
            "FAVOURITE",
            ft.Icons.FAVORITE_BORDER,
            on_click=on_heart_clicked,
            expand=True,
            label_size=9 if android_mode else 11,
        )

        bottom_panel = ft.Container(
            bgcolor=ft.Colors.with_opacity(0.10, ft.Colors.WHITE),
            border_radius=make_radius(12),
            padding=make_padding(2, 4, 2, 4),
            content=ft.Column(
                spacing=2,
                controls=[
                    ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        controls=[now_playing_text],
                    ),
                    ft.Row(
                        spacing=0,
                        controls=[btn_recordings, btn_timer],
                    ),
                    ft.Row(
                        spacing=0,
                        controls=[btn_rec, btn_play, btn_stop, btn_heart],
                    ),
                ],
            ),
        )

        main_column = ft.Column(
            expand=True,
            spacing=8,
            controls=[
                top_search_row,
                ft.Row(spacing=8, controls=[btn_all_tab, btn_fav_tab]),
                status_bar,
                tabs_pager,
                bottom_panel,
            ],
        )

        # Keep the whole interface clear of the Android status and navigation
        # bars. SafeArea also preserves the bottom system inset when the
        # keyboard is shown, while the station list remains the flexible area.
        if android_mode and hasattr(ft, "SafeArea"):
            page.add(
                ft.SafeArea(
                    expand=True,
                    avoid_intrusions_top=True,
                    avoid_intrusions_bottom=True,
                    maintain_bottom_view_padding=True,
                    content=main_column,
                )
            )
        else:
            page.add(main_column)
        refresh_list_ui()
        update_bottom_buttons_ui()

        async def _setup_notifications():
            """Ask for the notification permission (Android 13+) at start-up.

            Without it the player notification (station name and play/pause,
            previous, next buttons) is not shown in the notification shade.
            If notifications stay off, offer to open the settings - once only.
            """
            service = getattr(audio_player, "service", None)
            if not (android_mode and service is not None):
                return
            try:
                await asyncio.sleep(1.5)  # let the native service attach
                status = await service.request_notification_permission()
                enabled = await service.notifications_enabled()
                print(f"Notification permission: {status}; enabled={enabled}", flush=True)
                flag_file = DATA_DIR / "notification_prompt_shown.json"
                if enabled or flag_file.exists():
                    return
                flag_file.write_text("1", encoding="utf-8")

                def _close(_ev=None):
                    notif_dlg.open = False
                    page.update()

                def _open_settings(_ev=None):
                    _close()
                    page.run_task(service.open_notification_settings)

                notif_dlg = ft.AlertDialog(
                    modal=True,
                    bgcolor=ft.Colors.GREY_900,
                    title=ft.Text("Notifications are off", weight=ft.FontWeight.BOLD, size=16),
                    content=ft.Text(
                        "Turn on notifications to see the station name and the "
                        "play / pause / next / previous buttons in the notification shade.",
                        size=13,
                    ),
                    actions=[
                        ft.TextButton("LATER", on_click=_close),
                        ft.TextButton("OPEN SETTINGS", on_click=_open_settings),
                    ],
                    actions_alignment=ft.MainAxisAlignment.END,
                )
                page.overlay.append(notif_dlg)
                notif_dlg.open = True
                page.update()
            except Exception as exc:
                print(f"Notification setup skipped: {type(exc).__name__}: {exc}", flush=True)

        page.run_task(_setup_notifications)
        if not rb_countries or not rb_countries_fresh:
            page.run_task(rb_refresh_countries)

    except Exception:
        err_text = traceback.format_exc()
        page.controls.clear()
        page.add(
            ft.Column(
                scroll=ft.ScrollMode.AUTO,
                expand=True,
                controls=[
                    ft.Text("STARTUP ERROR:", color=ft.Colors.RED_400, weight=ft.FontWeight.BOLD, size=14),
                    ft.Text(err_text, selectable=True, size=12),
                ],
            )
        )
        page.update()


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main)
    elif hasattr(ft, "app"):
        ft.app(target=main)
    else:
        raise RuntimeError("Flet start function (ft.run / ft.app) not found")
