"""Child-left-in-car safety system: circuit data shared by schematic and PCB generators.

Derived from the Multisim drawing-layer netlist of child_safety_work.ms14 (old refdes in comments),
with the requested additions: power switch + red power LED, scenario LEDs, reset button,
real ADC0804 (self-clocked, free-running) and 74HC logic consolidated into packages.
"""

FP = {
    'DIP8': 'Package_DIP:DIP-8_W7.62mm',
    'DIP14': 'Package_DIP:DIP-14_W7.62mm',
    'DIP16': 'Package_DIP:DIP-16_W7.62mm',
    'DIP20': 'Package_DIP:DIP-20_W7.62mm',
    'R': 'Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal',
    'C': 'Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm',
    'CP5': 'Capacitor_THT:CP_Radial_D5.0mm_P2.00mm',
    'CP6': 'Capacitor_THT:CP_Radial_D6.3mm_P2.50mm',
    'LED': 'LED_THT:LED_D5.0mm',
    'POT': 'Potentiometer_THT:Potentiometer_Alps_RK09K_Single_Vertical',
    'BTN': 'Button_Switch_THT:SW_PUSH_6mm',
    'SLIDE': 'Button_Switch_THT:SW_CK_JS202011CQN_DPDT_Straight',
    'USBC': 'Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal',
    'BUZ': 'Buzzer_Beeper:Buzzer_12x9.5RM7.6',
    'TO92': 'Package_TO_SOT_THT:TO-92_Inline',
    'DO35': 'Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal',
    'HOLE': 'MountingHole:MountingHole_4.3mm_M4',
    'HDR2': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
    'TP': 'TestPoint:TestPoint_Keystone_5005-5009_Compact',
}

V, G, NC = '+5V', 'GND', None

def R(ref, val, a, b, mpn=None, note=''):
    return dict(ref=ref, sym='Device:R', value=val, fp=FP['R'], pins={'1': a, '2': b}, mpn=mpn or f'Resistor {val} 1/4W', note=note)

def C(ref, val, a, b, note=''):
    return dict(ref=ref, sym='Device:C', value=val, fp=FP['C'], pins={'1': a, '2': b}, mpn=f'Ceramic {val} 50V', note=note)

def CP(ref, val, pos, neg, fp='CP5', note=''):
    return dict(ref=ref, sym='Device:C_Polarized', value=val, fp=FP[fp], pins={'1': pos, '2': neg}, mpn=f'Electrolytic {val} 16V', note=note)

def LED(ref, color, a, k, note=''):
    return dict(ref=ref, sym='Device:LED', value=f'LED_{color}', fp=FP['LED'], pins={'2': a, '1': k}, mpn=f'5mm LED {color}', note=note)

def BTN(ref, val, a, b, note=''):
    return dict(ref=ref, sym='Switch:SW_Push', value=val, fp=FP['BTN'], pins={'1': a, '2': b}, mpn='Tactile switch 6x6mm THT', note=note)

def N555(ref, trig, out, rst, cv, thr, dis, note=''):
    return dict(ref=ref, sym='Timer:NE555P', value='NE555P', fp=FP['DIP8'], mpn='NE555P',
                pins={'1': G, '2': trig, '3': out, '4': rst, '5': cv, '6': thr, '7': dis, '8': V}, note=note)

PARTS = [
    # ---------------- power ----------------
    dict(ref='J1', sym='Connector:USB_C_Receptacle_PowerOnly_6P', value='USB_C (5V in)', fp=FP['USBC'],
         mpn='GCT USB4125-GF-A (USB-C power-only, 6P)',
         pins={'A9': 'VBUS', 'B9': 'VBUS', 'A12': G, 'B12': G, 'SH': G,
               'A5': 'USB_CC1', 'B5': 'USB_CC2'},
         note='5 V power input, USB-C power-only'),
    R('R18', '5.1k', 'USB_CC1', G, note='USB-C CC1 pull-down: tells a USB-C charger to supply 5 V'),
    R('R19', '5.1k', 'USB_CC2', G, note='USB-C CC2 pull-down (other plug orientation)'),
    dict(ref='SW1', sym='Switch:SW_DPDT_x2', value='ON/OFF', fp=FP['SLIDE'], mpn='C&K JS202011CQN',
         pins={'2': 'VBUS', '1': V, '3': NC, '5': 'VBUS', '4': V, '6': NC},
         note='System on/off switch (course req. 6); 0.3 A/pole, both poles in parallel'),
    CP('C1', '100u', V, G, fp='CP6', note='Bulk supply capacitor'),
    R('R1', '1k', V, 'PWR_LED_A'),
    LED('D1', 'Red', 'PWR_LED_A', G, note='POWER: red, lit only when the system is on (course req. 7)'),

    # ---------------- weight sensor (old R13, R1, R2, U5A LM339, R16) ----------------
    dict(ref='RV1', sym='Device:R_Potentiometer', value='10k WEIGHT', fp=FP['POT'], mpn='Alps RK09K1130A5R 10k linear',
         pins={'1': V, '2': 'WEIGHT_IN', '3': G}, note='Simulated seat weight sensor (old R13)'),
    R('R2', '1k', V, 'WREF', note='old R2'),
    R('R3', '1k', 'WREF', G, note='old R1'),
    dict(ref='U1', sym='Comparator:LM339', value='LM339N', fp=FP['DIP14'], mpn='LM339N',
         pins={'5': 'WEIGHT_IN', '4': 'WREF', '2': 'WEIGHT',
               '7': G, '6': G, '1': NC, '11': G, '10': G, '13': NC, '9': G, '8': G, '14': NC,
               '3': V, '12': G}, note='Weight comparator (old U5A/U11); spare units grounded'),
    R('R4', '10k', V, 'WEIGHT', note='Open-collector pull-up (old R16)'),

    # ---------------- door switch + 11 s one-shot (old S2, R6, U5 555, R5, C2, C6, R3) ----------------
    BTN('SW2', 'DOOR', 'DOOR_SW', G, note='Driver door open/close (old S2)'),
    R('R5', '10k', V, 'DOOR_SW', note='old R6'),
    N555('U2', 'DOOR_SW', 'DOOR_PULSE', V, 'U2_CV', 'U2_TH', 'U2_TH', note='Door one-shot (old U5), T=1.1*1M*10u=11 s'),
    R('R6', '1M', V, 'U2_TH', note='old R5'),
    CP('C2', '10u', 'U2_TH', G, note='old C2'),
    C('C3', '10n', 'U2_CV', G, note='old C6'),
    R('R7', '10k', 'DOOR_PULSE', G, note='old R3'),

    # ---------------- reset (old R4/C1 and R9/C4 power-on RCs, merged) + reset button ----------------
    R('R8', '10k', V, 'RST_N', note='Power-on reset (old R4/R9)'),
    C('C4', '1u', 'RST_N', G, note='Power-on reset (old C1/C4)'),
    BTN('SW3', 'RESET', 'RST_N', G, note='NEW: clears all flip-flops after an event'),

    # ---------------- door counter: two D flip-flops (old U3, U6 7474) ----------------
    dict(ref='U3', sym='74xx:74HCT74', value='74HCT74', fp=FP['DIP14'], mpn='SN74HCT74N',
         pins={'2': V, '3': 'DOOR_PULSE', '4': V, '1': 'RST_N', '5': 'DOOR1', '6': NC,
               '12': 'DOOR1', '11': 'DOOR_PULSE', '10': V, '13': 'RST_N', '9': 'DOOR2', '8': NC,
               '7': G, '14': V}, note='Door event counter (old U3 + U6)'),

    # ---------------- AND gates (old U4, U10, U16, U22 7408) ----------------
    dict(ref='U4', sym='74xx:74LS08', value='74HCT08', fp=FP['DIP14'], mpn='SN74HCT08N',
         pins={'1': 'WEIGHT', '2': 'DOOR2', '3': 'N_WD',          # old U4
               '4': 'DOOR_PULSE', '5': 'N_WD', '6': 'N_FW',       # old U10
               '9': 'WEIGHT', '10': 'LATCH', '8': 'ALARM',        # old U16 -> Second_warning
               '12': 'ALARM', '13': 'HIGH_TEMP', '11': 'BUZ_G',   # old U22 -> buzzer gate
               '7': G, '14': V}, note='Quad AND (old U4, U10, U16, U22)'),

    # ---------------- inverters (old U14, U12 7404) + LED drivers ----------------
    dict(ref='U5', sym='74xx:74HCT04', value='74HCT04', fp=FP['DIP14'], mpn='SN74HCT04N',
         pins={'1': 'N_FW', '2': 'FIRST_WARN_N',            # old U14
               '3': 'WARN1', '4': 'CLK2',                   # old U12
               '5': 'WEIGHT', '6': 'LED_CHILD_K',           # NEW child-present LED driver
               '9': 'DOOR_PULSE', '8': 'LED_DOOR_K',        # NEW driver-left LED driver
               '11': 'HIGH_TEMP', '10': 'LED_HOT_K',        # NEW high-temperature LED driver
               '13': G, '12': NC,
               '7': G, '14': V}, note='Hex inverter (old U14, U12) + LED sink drivers'),

    # ---------------- first warning one-shot (old U8/U9 555, R8, C3, C8) ----------------
    N555('U6', 'FIRST_WARN_N', 'WARN1', V, 'U6_CV', 'U6_TH', 'U6_TH', note='First warning one-shot, T=1.1*510k*10u=5.6 s, but the output stays high while TRIG is held low by the 11 s door pulse'),
    R('R9', '510k', V, 'U6_TH', note='old R8 (500k -> E24 510k)'),
    CP('C5', '10u', 'U6_TH', G, note='old C3'),
    C('C6', '10n', 'U6_CV', G, note='old C8'),
    R('R10', '220', 'WARN1', 'LED_WARN_A'),
    LED('D2', 'Yellow', 'LED_WARN_A', G, note='NEW: FIRST WARNING (yellow)'),

    # ---------------- second warning latch (old U15 7474) ----------------
    dict(ref='U7', sym='74xx:74HCT74', value='74HCT74', fp=FP['DIP14'], mpn='SN74HCT74N',
         pins={'2': V, '3': 'CLK2', '4': V, '1': 'RST_N', '5': 'LATCH', '6': NC,
               '12': G, '11': G, '10': V, '13': V, '9': NC, '8': NC,
               '7': G, '14': V}, note='Second-warning latch (old U15); FF2 unused, inputs tied'),

    # ---------------- alarm blinker (old U17 555, R10, R11, C5, R7, red LED) ----------------
    N555('U8', 'U8_TH', 'BLINK', 'ALARM', 'U8_CV', 'U8_TH', 'U8_DIS', note='Alarm LED blinker (old U17), ~1 Hz'),
    R('R11', '10k', V, 'U8_DIS', note='old R10'),
    R('R12', '68k', 'U8_DIS', 'U8_TH', note='old R11'),
    CP('C7', '10u', 'U8_TH', G, note='old C5'),
    C('C8', '10n', 'U8_CV', G),
    R('R13', '220', 'BLINK', 'LED_ALARM_A', note='old R7'),
    LED('D3', 'Red', 'LED_ALARM_A', G, note='SECOND WARNING: blinking red (old LED)'),

    # ---------------- temperature: pot -> ADC0804 -> 2x 74HC85 (A > 0x0F, >= 31 C) ----------------
    dict(ref='RV2', sym='Device:R_Potentiometer', value='10k TEMP', fp=FP['POT'], mpn='Alps RK09K1130A5R 10k linear',
         pins={'1': V, '2': 'TEMP_IN', '3': G}, note='Simulated temperature sensor, 10 mV/C (old R14)'),
    dict(ref='U9', sym='child_safety:ADC0804', value='ADC0804LCN', fp=FP['DIP20'], mpn='ADC0804LCN',
         pins={'1': G, '2': G, '3': 'ADC_WR', '5': 'ADC_WR', '4': 'ADC_CLKIN', '19': 'ADC_CLKR',
               '6': 'TEMP_IN', '7': G, '8': G, '9': NC, '10': G, '20': V,
               '11': 'DB7', '12': 'DB6', '13': 'DB5', '14': 'DB4',
               '15': 'DB3', '16': 'DB2', '17': 'DB1', '18': 'DB0'},
         note='8-bit ADC, Vref = VCC = 5 V, free-running (INTR->WR)'),
    R('R14', '10k', 'ADC_CLKR', 'ADC_CLKIN', note='ADC clock R (f = 1/(1.1RC) ~ 600 kHz)'),
    C('C9', '150p', 'ADC_CLKIN', G, note='ADC clock C'),
    BTN('SW4', 'ADC START', 'ADC_WR', G, note='Start pulse for free-running mode (per A2D_Circuit.pdf)'),
    dict(ref='U10', sym='74xx:74HCT85', value='74HCT85', fp=FP['DIP16'], mpn='CD74HCT85E',
         pins={'15': 'DB7', '13': 'DB6', '12': 'DB5', '10': 'DB4',
               '1': G, '14': G, '11': G, '9': G,
               '4': 'CMP_GT', '3': 'CMP_EQ', '2': 'CMP_LT',
               '5': 'HIGH_TEMP', '6': NC, '7': NC, '8': G, '16': V},
         note='High nibble compare, B = 0000 (old U2/U6)'),
    dict(ref='U11', sym='74xx:74HCT85', value='74HCT85', fp=FP['DIP16'], mpn='CD74HCT85E',
         pins={'15': 'DB3', '13': 'DB2', '12': 'DB1', '10': 'DB0',
               '1': V, '14': V, '11': V, '9': V,
               '4': G, '3': V, '2': G,
               '5': 'CMP_GT', '6': 'CMP_EQ', '7': 'CMP_LT', '8': G, '16': V},
         note='Low nibble compare, B = 1111 -> alarm at code >= 16 (0.3125 V = 31 C) (old U13/U7)'),

    # ---------------- scenario LEDs (sunk by U5 inverters) ----------------
    R('R15', '680', V, 'LED_CHILD_A'),
    LED('D4', 'Blue', 'LED_CHILD_A', 'LED_CHILD_K', note='NEW: CHILD ON SEAT'),
    R('R16', '680', V, 'LED_DOOR_A'),
    LED('D5', 'Green', 'LED_DOOR_A', 'LED_DOOR_K', note='NEW: DRIVER DOOR / LEFT CAR'),
    R('R17', '680', V, 'LED_HOT_A'),
    LED('D6', 'Amber', 'LED_HOT_A', 'LED_HOT_K', note='NEW: HIGH TEMPERATURE'),

    # ---------------- buzzer driver (old Q3 2N7000, LS1) ----------------
    dict(ref='Q1', sym='Transistor_FET:2N7000', value='2N7000', fp=FP['TO92'], mpn='2N7000',
         pins={'1': G, '2': 'BUZ_G', '3': 'BUZ_N'}, note='old Q3'),
    dict(ref='BZ1', sym='Device:Buzzer', value='Buzzer 5V', fp=FP['BUZ'], mpn='Active buzzer 5V 12mm',
         pins={'1': V, '2': 'BUZ_N'}, note='old LS1'),
    dict(ref='D7', sym='Device:D', value='1N4148', fp=FP['DO35'], mpn='1N4148',
         pins={'1': V, '2': 'BUZ_N'}, note='Flyback protection'),

    # ---------------- lab demo aids ----------------
    dict(ref='J2', sym='Connector_Generic:Conn_01x02', value='BENCH 5V IN', fp=FP['HDR2'],
         mpn='Pin header 1x02 2.54mm', pins={'1': 'VBUS', '2': G},
         note='Lab bench supply 5 V input (before the ON/OFF switch). Use USB-C OR this, not both'),
]

# scope test points (loop: a probe hook clips on)
TPS = [('TP1', 'ADC_CLKIN', 'ADC CLK'), ('TP2', 'DOOR_PULSE', 'DOOR P'), ('TP3', 'WARN1', 'WARN 1'),
       ('TP4', 'ALARM', 'WARN 2'), ('TP5', 'HIGH_TEMP', 'HOT'), ('TP6', G, 'GND'), ('TP7', G, 'GND')]
for ref, n, lbl in TPS:
    PARTS.append(dict(ref=ref, sym='Connector:TestPoint', value=lbl, fp=FP['TP'], mpn='Keystone 5006 (black)' if n == G else 'Keystone 5005 (red)',
                      pins={'1': n}, note=f'Scope test point: {n}'))

# decoupling 100 nF per IC
for i, u in enumerate(['U1', 'U2', 'U3', 'U4', 'U5', 'U6', 'U7', 'U8', 'U9', 'U10', 'U11']):
    PARTS.append(C(f'C{10 + i}', '100n', V, G, note=f'Decoupling {u}'))

HOLES = ['H1', 'H2', 'H3', 'H4']

def nets():
    s = set()
    for p in PARTS:
        s |= {n for n in p['pins'].values() if n}
    return sorted(s)

if __name__ == '__main__':
    from collections import Counter
    c = Counter(n for p in PARTS for n in p['pins'].values() if n)
    for n, k in sorted(c.items()):
        print(f'{n:14s} {k}', '  <-- single pin!' if k < 2 else '')
    print(len(PARTS), 'parts', len(c), 'nets')
