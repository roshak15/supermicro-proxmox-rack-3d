# Technický audit 18U racku, síťové infrastruktury, kabeláže a vnitřku disků (`v1.2.0 → v1.3.0`)

Tento dokument shrnuje inženýrský audit současného stavu projektu **`supermicro-proxmox-rack-3d` (`v1.2.0`, commit `fd85013`)** oproti skutečnému produkčnímu datacentrovému racku a skutečné mechanické rozborce enterprise disků.

---

## 1. Mapa obsazení 18U racku (`U01–U18`) — Co tam je a co zeje prázdnotou

Rozměr skříně: `600 × 950 × 1000 mm` (`EIA-310-D`, rozteč `1U = 44,45 mm`, `Z_U1 = 100,0 mm`, `Z_U18_top = 900,1 mm`, přední ližina `Y = -380,0 mm`, zadní ližina `Y = +320,0 mm`).

| U pozice | Rozsah `Z` (mm) | Současný stav (`v1.2.0`) | Verdikt auditu & návrh pro `v1.3.0` |
|---:|---|---|---|
| **`U18`** | `855,65 – 900,10` | ❌ **Prázdné (bez záslepky)** | **Chybí WAN / BGP Edge Router!** Ideální pozice pro tvůj **MikroTik Router** (např. `CCR2216-1G-12XS-2XQ`). |
| **`U17`** | `811,20 – 855,65` | ❌ **Prázdné (bez záslepky)** | **Slot pro přepínatelnou Variantu B (`FortiGate NGFW`)**, ve **Variantě A (`1× MikroTik`)** osazeno `1U Blanking Panelem`. |
| **`U16`** | `766,75 – 811,20` | ⚠️ Generický `Rack_ToR_Switch_1U` | Nahradit tvým **reálným 1U Switchem** z vedlejšího projektu (`MikroTik CRS...`). |
| **`U15`** | `722,30 – 766,75` | ❌ **Prázdné** | **Kriticky chybí `1U Patch Panel` (24× Keystone RJ45 + LC Duplex OM4 optická kazeta) s přední vyvazovací lištou!** Dnes letí kabely ze serverů bez patch panelu přímo do čela switche. |
| **`U14`** | `677,85 – 722,30` | ❌ **Prázdné** | **Chybí `1U OOB Management Switch` (1GbE RJ45)** pro out-of-band správu (`AST2600 IPMI` na `pve1–pve3`, `JBOD`, `2U UPS SNMP`, `PDU-A/B`, konzole `MikroTik` & `FortiGate`). |
| **`U12–U13`** | `588,95 – 677,85` | ❌ **Otevřená díra 2U** | **Aerodynamický zkrat (Hot-to-Cold Aisle recirculation)!** Chybí nacvakávací **`1U Blanking Panely`** (skrývatelné). |
| **`U11`** | `544,50 – 588,95` | ✅ **`pve1` (`AS-1115CS-TNR`)** | Hero server (15 dílů, výsuv `-630 mm` ven před rack → při rozložení vně racku **nekoliduje** s `U12–U18` uvnitř racku). |
| **`U10`** | `500,05 – 544,50` | ❌ **Otevřená díra 1U** | Osadit skrývatelným `1U Blanking Panelem`. |
| **`U09`** | `455,60 – 500,05` | ⚠️ **`pve2` (`AS-1115CS-TNR`)** | Má silové 2N kabely, **ale nemá ani jeden síťový 25GbE DAC ani IPMI kabel!** |
| **`U08`** | `411,15 – 455,60` | ❌ **Otevřená díra 1U** | Osadit skrývatelným `1U Blanking Panelem`. |
| **`U07`** | `366,70 – 411,15` | ⚠️ **`pve3` (`AS-1115CS-TNR`)** | Má silové 2N kabely, **ale chybí mu 25GbE DAC, IPMI kabel i SAS4 multipath k JBODu!** |
| **`U06`** | `322,25 – 366,70` | ❌ **Otevřená díra 1U** | Osadit skrývatelným `1U Blanking Panelem`. |
| **`U04–U05`** | `233,35 – 321,35` | ⚠️ **`Rack_JBOD_2U_12Bay` (`CSE-826`)** | Má 12 výsuvných šuplíků, ale **horní víko šasi JBODu nejde odklopit**, takže není vidět vnitřní `SAS4 backplane` a `3× 80mm` fan stěna. |
| **`U03`** | `188,90 – 233,35` | ❌ **Otevřená díra 1U** | Osadit `1U Blanking Panelem` (případně zemnicí Cu sběrnicí vzadu). |
| **`U01–U02`** | `100,00 – 187,50` | ⚠️ **`Rack_UPS_2U` (`3000 VA`)** | Má výstup `C19 → PDU-A`, ale **chybí přívodní `IEC C20 / CEE 16A` kabel ze sítě** a **SNMP/NUT patchcord** do OOB switche! |

---

## 2. Audit síťové vrstvy a kabeláže / patchcordů

### A. Co v síti a kabeláži dnes chybí
1. **Žádný L3 WAN/BGP Router ani NGFW Firewall:** Rack dnes končí na L2 `ToR Switchi (U16)`. Chybí vstupní optická WAN trasa od ISP, hraniční router (**MikroTik**) a bezpečnostní NGFW vrstva (**FortiGate**) pro oddělení DMZ, produkčních VM, Podman kontejnerů, storage sítě a IPMI managementu.
2. **Nezapojené clusterové uzly `pve2` a `pve3`:** V [`parts_rack_chassis.py`](file:///home/antigravity/roshak15/supermicro-proxmox-rack-3d/scripts/parts_rack_chassis.py#L437-L448) vedou `2× 25GbE SFP28 DAC` a `1× žlutý CAT6A IPMI` **pouze z `pve1`**. Uzly `pve2` a `pve3` mají zadní porty úplně prázdné (v reálu by `pve2` a `pve3` nemohly replikovat Ceph ani přijmout Live Migration!).
3. **Chybějící Patch Panel a přední patchcordy:** V reálném racku jdou metalické kabely (`IPMI`, `UPS SNMP`, `PDU-A/B`, `RJ45 uplink`) zezadu na **1U Keystone Patch Panel (`U15`)** a zepředu jsou proklemovány krátkými barevně rozlišenými **patchcordy s krytkami (boots)** přes vyvazovací lištu do portů OOB switche / routeru / FortiGate. Stejně tak optické WAN a inter-rack trasy končí v **LC/OM4 kazetě** patch panelu.
4. **Kabeláž nejde skrývat po vrstvách (`Rack_Cabling` je 1 slepený mesh):** Dnes lze skrýt jen **všechny kabely najednou**. Když je před čelem switche a routeru svazek předních patchcordů a DAC kabelů, technik potřebuje jedním klikem **skrýt jen přední patchcordy** (aby viděl popisky portů a SFP klece), ale nechat viditelné zadní 2N napájení nebo SAS4 kabely!
5. **Chybí zemnění (PE) a zadní vyvazovací žlaby (CMA):** Chybí zeleno-žlutý zemnicí vodič (`M6 PE lug`) spojující rám racku, PDU a UPS, a volitelné kabelové rameno `MCP-290-00152-0N` (CMA), díky kterému lze `pve1` vysunout za chodu bez vytržení zadních kabelů.

---

## 3. Audit rozborky vnitřku disků (`WD Ultrastar DC SN861` & `WD Ultrastar DC HC590`)

V `v1.2.0` jsme v [`parts_jbod_drives.py`](file:///home/antigravity/roshak15/supermicro-proxmox-rack-3d/scripts/parts_jbod_drives.py#L53-L292) vytvořili **4 základní vrstvy** pro každý disk. Při detailním pohledu zblízka jsou ale klíčové vnitřní součástky stále **slepené do jednoho statického meshe**:

### A. Co je dnes slepené uvnitř `WD Ultrastar DC SN861` (2.5" U.3 Gen5 NVMe, `Bay 0`)
| Současný uzel | Co je v něm slepené dohromady | Co musíme oddělit pro skutečnou rozborku vnitřku (`v1.3.0`) |
|---|---|---|
| `WD_SN861_TopCover_TIM` | CNC žebrovaný kryt + šroubky + všechny 3 TIM polštářky | Oddělit **4× rohové Torx šrouby**, **CNC hliníkový chladič** a samostatnou vrstvu **tvarovaných silikonových TIM teplovodivých polštářků** (růžový pro ASIC/DRAM, modrý pro NAND). |
| `WD_SN861_PCB_PLP` | Zelená PCB + řadič + rozvaděč tepla řadiče + DRAM + 8× NAND + 8× PLP kondenzátory + SFF-8639 | Oddělit: **1) IHS víčko PCIe Gen5 ×4 řadiče** (odhalí křemíkový čip `Silicon Die` pod ním!), **2) Rozkrojené / otevřené pouzdro `BiCS 3D TLC NAND`** (ukáže 16 vrstvených křemíkových die se zlatým *wire-bondingem*!), **3) Modul/banku 8× PLP kondenzátorů + PMIC** (samostatně zvýraznitelná a vysunutelná nad PCB), **4) Základní PCB s DRAM a zlatým U.3 `SFF-8639` konektorem**. |
| `WD_SN861_BaseTray` + `WD_SN861_Caddy` | Disk sedí trvale v úrovni caddy | Umožnit **úplné vyjmutí holého U.3 disku z 2.5" Supermicro rámečku** a teprve nad ním rozložit všech **8 vnitřních vrstev SSD**! |

### B. Co je dnes slepené uvnitř `WD Ultrastar DC HC590` (3.5" HelioSeal 26 TB HDD, `JBOD Slot 0`)
| Současný uzel | Co je v něm slepené dohromady | Co musíme oddělit pro skutečnou rozborku vnitřku (`v1.3.0`) |
|---|---|---|
| `WD_HC590_Caddy_PCB` | 3.5" LFF šuplík + odlitek HDA komory + spodní elektronická PCB | **Zásadní nedostatek!** V reálu je spodní řídicí **PCB (modro-zelená deska ze spodní strany se SAS SoC, motor driverem, OptiNAND iNAND UFS čipem, tlumicí pěnou a 20pinovým elastomerovým HDA konektorem)** přišroubovaná zespodu na hliníkový odlitek **HDA komory** a obě části jsou vložené do **3.5" Supermicro LFF rámečku** → musíme to rozdělit na **3 samostatné uzly** (`Caddy` / `HDA Cast Deck` / `Bottom OptiNAND Controller PCB`)! |
| `WD_HC590_HelioCover` | Laserem svařené víko + těsnění + šrouby | Doplnit vnitřní **akustický tlumič turbulence hélia (shroud damper)** a **bílou kapsli getteru / vysoušedla (desiccant + charcoal filter)** v rohu komory. |
| `WD_HC590_Platters_11x` | Všech 11 ploten + distanční kroužky + horní přítlačná příruba + celý FDB motor | Oddělit: **1) Horní přítlačnou přírubu vřetene (`Spindle Top Clamp Ring` + 6× Torx)**, **2) Horní oddělenou ukázkovou plotnu + distanční kroužek** (vznášející se nad zbylým 10plotnovým svazkem, aby byl vidět zrcadlový ePMR povrch z obou stran!), **3) Vnitřní 12pólový měděný stator bezkartáčového FDB motoru** pod nábojem vřetene! |
| `WD_HC590_HSA_VCM` | Horní magnet VCM + spodní magnet VCM + raménko s cívkou + oranžová rampa | **Klíčové pro pochopení funkce HDD!** Dokud je horní neodymový magnet přilepený k raménku, **není vidět plochá měděná cívka (Voice Coil)** uvnitř magnetické mezery! Musíme oddělit: **1) Horní poniklovaný neodymový VCM magnetický pól (`VCM Top Magnet Yoke`)**, **2) Otočný hřeben `HSA Actuator Comb` s měděnou cívkou, kuličkovým ložiskem čepu, zlatým flex preampem a 22 mikro-hlavičkami** (který navíc za chodu v náhledu jemně kmitá po stopách ploten — *seek motion*!), **3) Samostatnou oranžovou parkovací rampu (`Load/Unload Ramp`)** na okraji ploten! |

---

## 4. Shrnutí priorit pro `v1.3.0`

1. **Modulární síťová patra `U14–U18` s přepínáním topologie:**
   - **Varianta 1 (`1× MikroTik`):** tvůj `MikroTik Router` (`U18`) + tvůj `1U Switch` (`U16`) + `1U Patch Panel` (`U15`) + `1U OOB Mgmt Switch` (`U14`) + `1U Blanking Panel` (`U17`).
   - **Varianta 2 (`MikroTik + FortiGate`):** tvůj `MikroTik Router` (`U18`, BGP WAN Edge) + tvůj/náš `FortiGate NGFW` (`U17`, L7 UTM/IPS/SD-WAN) + tvůj `1U Switch` (`U16`) + `1U Patch Panel` (`U15`) + `1U OOB Mgmt Switch` (`U14`).
2. **Kompletní strukturovaná kabeláž všech serverů (`pve1–pve3`) s nezávislým skrýváním vrstev** (`Přední Patchcordy`, `25G/100G DAC`, `Silové 2N A/B`, `SAS4 Storage`, `Záslepky Blanking Panels`).
3. **Hluboká 8–9dílná vnitřní rozborka obou disků (`WD SN861` + `WD HC590`)** včetně odklápěcího IHS řadiče / 3D NAND řezu u SSD a odděleného horního magnetu VCM, měděné cívky, FDB statoru, parkovací rampy, spodní OptiNAND PCB a animovaného *seek* pohybu hlaviček u HDD (+ odklápěcí víko `2U JBOD CSE-826`).
