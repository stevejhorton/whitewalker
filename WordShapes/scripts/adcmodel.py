"""ADC energy implication of the MAC bit requirements (Steve 2026-12-08: 'test it' on the claim that converter energy rises steeply with bits).
A CALCULATION from published scaling laws, not a measurement and not a circuit simulation. Inputs: bits needed for 2% output error from macnoise.py: no outliers 7.6, outliers + global scale 10.0, outliers + per-channel migration 7.8.
Laws: Walden/empirical 2x energy per bit; thermal-noise-limited (Schreier) 4x per bit (the cited literature says real converters sit between, 2x at low resolution and 4x at high).
Also: ADC energy is shared over N_in rows of one column, so per-MAC share is E_ADC/N_in; show how many input rows are needed to keep ADC energy per MAC below a given multiple of a cell's own energy (cell energy and ADC figure of merit are unknown here, so the ratio is a free parameter).
Pre-registered: outliers with a global scale cost >= 4x the ADC energy of the migrated case under the 2x-per-bit law and >= 16x under the 4x law (2.2 extra bits: 2^2.2 = 4.6, 4^2.2 = 21)."""
import math
bits={'no outliers':7.6,'outliers, global scale':10.0,'outliers, migrated':7.8}
print('ADC energy per conversion relative to the no-outlier case:')
print(f'  {"case":26s}{"bits":>6s}{"2x/bit":>10s}{"4x/bit":>10s}')
for k,b in bits.items(): print(f'  {k:26s}{b:6.1f}{2**(b-7.6):10.1f}{4**(b-7.6):10.1f}')
print(f'\nglobal scale vs migrated: {2**(10-7.8):.1f}x (2x law), {4**(10-7.8):.1f}x (4x law)')
print('\nrows N_in sharing one ADC needed so ADC energy per MAC <= k x cell energy, as a function of ratio R = FOM_per_step / E_cell (unknown, free parameter):')
print('  N_in >= 2^b * R / k  (2x law)')
for R in (0.1,1,10):
    row=[f'R={R:<4}']
    for k,b in bits.items(): row.append(f'{k}: {2**b*R/1:,.0f}')
    print('  '+' | '.join(row)+'   (k=1)')
