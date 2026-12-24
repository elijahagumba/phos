# Diagnosis: residuals, hops, and under-threshold misses

Two predictions were wrong. At least half of the under-threshold misses
were not `large but under-scored`: 1 of 16 is. The CHECK catch of
`conditioned` is 43 of 50 against the champion's 40, and that extra catch
came with 350 alerts against 337.

The named residuals held. On thermal 772004 the tampered valves peak at
2.46e11 and 2.31e11. On thermal 772018 the tampered flow peaks at 5.18e11.
The hop re-score found 2,345 of 2,961 declared links. Invented edges stayed
19,104. Invented per found is 8.15, so the noise conclusion still holds.

Development only. The control reproduced 80 of 100 tamper windows and 679
alerts.

| arm | half | caught | alerts | quiet alerts |
|---|---|---:|---:|---:|
| atlas-v1-consistency | all 100 | 80/100 | 679 | 446 |
| atlas-v1-consistency | FIT | 40/50 | 342 | 224 |
| atlas-v1-consistency | CHECK | 40/50 | 337 | 222 |
| conditioned | FIT | 40/50 | 350 | 224 |
| conditioned | CHECK | 43/50 | 350 | 222 |
| conditioned | all 100 | 83/100 | 700 | 446 |

Quiet alerts are kept alerts outside the tamper window. The FIT/CHECK
split is `split.json`. FIT is odd seeds. CHECK is even seeds.

## The two named residuals

On 772004 the quiet fit has eight still channels. `HT.TC.202.PV` sits at
143.717762755 for the whole training run. Its one-dimensional standard
deviation is 0. The champion's two-dimensional standard deviation is
2.44e-12, so the channel stays live. The scored run has a sensor fault
that sticks that channel at 100.30 from 02:24:28. The faulted reading,
divided by 2.44e-12, is a residual of 1.78e13. The calibrated undetrended
score on that channel is 3.66e17. The two swapped valves are predicted
from the rest of the plant, including that channel. Their calibrated
undetrended peaks are 2.46e11 and 2.31e11, against training peaks of 1.04
and 1.01. The hour detrend then leaves a loop score of 0.

On 772018 the still channel is `UNIT-TEMPERATURE_SETPOINT-13-DEGC.PV`,
held at 41.1554910881. The champion's spread is 7.11e-15. The sensor
fault adds 2.42. The residual on that channel is 3.41e14, and the
calibrated score is 9.71e17. The tampered flow's calibrated undetrended
peak is 5.18e11, against a training peak of 1.01. The hour detrend again
leaves 0.

The cause is the still channel, the tiny training spread, and the sensor
fault already named on those runs. The tamper is not the cause. Both
plants were rebuilt the way the 17 December scoreboard built them.

## Every exploded residual

A signal is exploded when its peak calibrated undetrended loop score on
the scored run is at least 1,000,000 and the same peak on the quiet fit
is below 100. The threshold was not changed after the count. 464 signals
on 18 plants meet it. Each entry is the signal, then the training peak
and the scored peak.

batch_mix 775013 (30): RX_SI_1.PV 1->5.49e+08; RX_WI_1.PV 1->1.67e+09; RX_TT_1.PV 1.01->1.01e+09; RX_QT_1.PV 1->1.2e+08; RX_TC_1.PV 1->5.87e+15; RX_TJ_1.PV 1->3.49e+08; RX_YC_1.PV 1.01->2.35e+09; RX_FE_1.PV 1->2.06e+09; RX_SC_1.PV 1.01->3.73e+09; RX_JI_1.PV 1->3.28e+09; RX_SI_11.PV 1->1.18e+09; RX_WI_11.PV 1->2.08e+09; RX_TT_11.PV 1->2.09e+09; RX_QT_11.PV 1->1.06e+09; RX_TC_11.PV 1->5.87e+15; RX_TJ_11.PV 1->1.63e+08; RX_YC_11.PV 1->5.39e+08; RX_FE_11.PV 1->1.45e+09; RX_SC_11.PV 1->3.83e+09; RX_JI_11.PV 1->1.04e+09; RX_SI_21.PV 1->2.08e+09; RX_WI_21.PV 1->2.9e+09; RX_TT_21.PV 1->6.17e+08; RX_QT_21.PV 1->4.3e+09; RX_TC_21.PV 1->1.47e+16; RX_TJ_21.PV 1->2.82e+08; RX_YC_21.PV 1->4.22e+08; RX_FE_21.PV 1->3.46e+09; RX_SC_21.PV 1.02->1.22e+09; RX_JI_21.PV 1.02->2.17e+09

batch_mix 775018 (10): R_phase_101_VAL 1->3.24e+10; R_charge_101_pct_VAL 1->2.78e+10; R_temperature_101_degC_VAL 1.01->1.38e+10; R_conversion_101_pct_VAL 1.01->4.85e+10; R_temperature_setpoint_101_degC_VAL 1.02->8.69e+15; R_jacket_temperature_101_degC_VAL 1->1.94e+09; R_duty_101_pct_VAL 1.01->8.01e+10; R_feed_valve_101_pct_VAL 1->6.5e+10; R_agitator_speed_101_rpm_VAL 1.01->8.1e+10; R_agitator_power_101_kW_VAL 1->2.26e+10

hybrid 773006 (43): LT.1 1.01->1.63e+10; TT.1 1.02->7e+09; FT.1 1.01->3.41e+10; SC.1 1.01->5.55e+10; YC.1 1->3.48e+10; LC.1 1->1.08e+10; TC.1 1.03->8.39e+09; LT.2 1.02->2.36e+09; TT.2 1->1.49e+10; FT.2 1.01->1.87e+08; SC.2 1.02->2.39e+10; YC.2 1.02->9.13e+10; LC.2 1->6.44e+16; TC.2 1->6.44e+16; LT.3 1.02->6.39e+09; TT.3 1.02->5.5e+08; FT.3 1->1.31e+10; SC.3 1.02->2.72e+09; YC.3 1.01->3.18e+10; LC.3 1->6.44e+16; TC.3 1->6.44e+16; LT.11 1.01->8.41e+09; TT.11 1.02->6.02e+09; FT.11 1->1.52e+10; SC.11 1->6.35e+10; YC.11 1.01->1.92e+10; LC.11 1->6.44e+16; TC.11 1->5.96e+17; LT.12 1.04->1.87e+10; TT.12 1->1.67e+10; FT.12 1.02->1.21e+10; SC.12 1->3.81e+09; YC.12 1.02->9.67e+09; LC.12 1->6.44e+16; TC.12 1->6.44e+16; LT.13 1.02->4.14e+09; TT.13 1->4.27e+09; SC.13 1->6.56e+09; YC.13 1.01->3.73e+10; LC.13 1->6.44e+16; TC.13 1->6.44e+16; FT.4 1.03->1.26e+10; TA.14 1->7.43e+10

hybrid 773008 (28): TRANSFER-LEVEL-101-M 1->1.43e+10; TRANSFER-TEMPERATURE-101-DEGC 1.02->1.5e+09; TRANSFER-INFLOW-101-M3PH 1->1.18e+10; TRANSFER-PUMP_SPEED-101-PCT 1.01->1.09e+11; TRANSFER-DUTY-101-PCT 1->5.71e+09; TRANSFER-LEVEL_SETPOINT-101-M 1->1.64e+16; TRANSFER-TEMPERATURE_SETPOINT-101-DEGC 1->1.2e+17; TRANSFER-LEVEL-201-M 1->2.67e+10; TRANSFER-TEMPERATURE-201-DEGC 1->9.79e+08; TRANSFER-PUMP_SPEED-201-PCT 1->1.4e+09; TRANSFER-DUTY-201-PCT 1->6.57e+09; TRANSFER-LEVEL_SETPOINT-201-M 1->1.64e+16; TRANSFER-TEMPERATURE_SETPOINT-201-DEGC 1->1.64e+16; TRANSFER-LEVEL-102-M 1.01->7.41e+09; TRANSFER-TEMPERATURE-102-DEGC 1->1.12e+09; TRANSFER-INFLOW-102-M3PH 1->1.47e+10; TRANSFER-PUMP_SPEED-102-PCT 1.01->1.03e+11; TRANSFER-DUTY-102-PCT 1->3.8e+09; TRANSFER-LEVEL_SETPOINT-102-M 1->1.64e+16; TRANSFER-TEMPERATURE_SETPOINT-102-DEGC 1->1.64e+16; TRANSFER-LEVEL-202-M 1.02->1.67e+10; TRANSFER-TEMPERATURE-202-DEGC 1.01->3.51e+09; TRANSFER-PUMP_SPEED-202-PCT 1.01->1.21e+10; TRANSFER-DUTY-202-PCT 1->4.18e+09; TRANSFER-LEVEL_SETPOINT-202-M 1->1.64e+16; TRANSFER-TEMPERATURE_SETPOINT-202-DEGC 1->1.64e+16; TRANSFER-OUTFLOW-301-M3PH 1->4.98e+09; TRANSFER-AMBIENT-302-DEGC 1->2.12e+10

hybrid 773014 (44): LEVEL.101.M.PV 1->8.16e+11; TEMPERATURE.101.DEGC.PV 1.02->1.98e+11; INFLOW.101.M3PH.PV 1.04->5.01e+10; PUMP_SPEED.101.PCT.PV 1.01->3.72e+11; DUTY.101.PCT.PV 1.01->8.59e+10; LEVEL_SETPOINT.101.M.PV 1.02->3.39e+10; TEMPERATURE_SETPOINT.101.DEGC.PV 1.01->2.75e+18; LEVEL.201.M.PV 1.02->3.16e+11; TEMPERATURE.201.DEGC.PV 1.05->1.14e+11; INFLOW.201.M3PH.PV 1.04->5.4e+10; PUMP_SPEED.201.PCT.PV 1.02->5.52e+11; DUTY.201.PCT.PV 1.01->7.07e+11; LEVEL_SETPOINT.201.M.PV 1.01->2.75e+18; TEMPERATURE_SETPOINT.201.DEGC.PV 1.01->2.75e+18; LEVEL.301.M.PV 1.04->2.96e+11; TEMPERATURE.301.DEGC.PV 1->1.6e+11; INFLOW.301.M3PH.PV 1->2.03e+11; PUMP_SPEED.301.PCT.PV 1.02->1.64e+12; DUTY.301.PCT.PV 1.03->2.22e+11; LEVEL_SETPOINT.301.M.PV 1.01->2.75e+18; TEMPERATURE_SETPOINT.301.DEGC.PV 1.01->2.75e+18; LEVEL.102.M.PV 1.06->1.4e+11; TEMPERATURE.102.DEGC.PV 1.02->5.64e+10; INFLOW.102.M3PH.PV 1->6.39e+10; PUMP_SPEED.102.PCT.PV 1.01->3.36e+11; DUTY.102.PCT.PV 1.07->5.47e+11; LEVEL_SETPOINT.102.M.PV 1.01->2.75e+18; TEMPERATURE_SETPOINT.102.DEGC.PV 1.01->2.75e+18; LEVEL.202.M.PV 1.02->4.99e+11; TEMPERATURE.202.DEGC.PV 1.01->5.24e+10; INFLOW.202.M3PH.PV 1.04->8.52e+10; PUMP_SPEED.202.PCT.PV 1.03->6.26e+11; DUTY.202.PCT.PV 1.01->5.11e+11; LEVEL_SETPOINT.202.M.PV 1.01->2.75e+18; TEMPERATURE_SETPOINT.202.DEGC.PV 1.01->2.81e+19; LEVEL.302.M.PV 1.08->3.36e+11; TEMPERATURE.302.DEGC.PV 1.07->2.55e+11; INFLOW.302.M3PH.PV 1->3.37e+10; PUMP_SPEED.302.PCT.PV 1.01->1.83e+12; DUTY.302.PCT.PV 1.01->3.54e+11; LEVEL_SETPOINT.302.M.PV 1.01->2.75e+18; TEMPERATURE_SETPOINT.302.DEGC.PV 1.01->2.75e+18; OUTFLOW.401.M3PH.PV 1.02->1.87e+11; AMBIENT.402.DEGC.PV 1.02->1.49e+11

hybrid 773015 (15): level-101-m 1.02->3.77e+08; temperature-101-degC 1->2.32e+09; pump_speed-101-pct 1->2.98e+09; duty-101-pct 1.03->7.72e+09; level_setpoint-101-m 1.03->2.48e+16; temperature_setpoint-101-degC 1.03->2.48e+16; level-201-m 1.01->3.84e+08; temperature-201-degC 1.02->5.18e+09; inflow-201-m3ph 1.06->9.07e+07; pump_speed-201-pct 1.03->2.11e+09; duty-201-pct 1.01->5.27e+09; level_setpoint-201-m 1.03->8.06e+16; temperature_setpoint-201-degC 1.03->2.48e+16; outflow-301-m3ph 1.02->2.33e+09; ambient-302-degC 1.01->4.05e+08

hybrid 773017 (15): HX.level.1.m 1->3.99e+10; HX.temperature.1.degC 1->7.84e+09; HX.inflow.1.m3ph 1->7.24e+09; HX.pump_speed.1.pct 1.01->2.81e+09; HX.duty.1.pct 1->3.74e+10; HX.level_setpoint.1.m 1->4.13e+16; HX.temperature_setpoint.1.degC 1->1.18e+16; HX.level.2.m 1->5.61e+10; HX.temperature.2.degC 1->1.06e+10; HX.pump_speed.2.pct 1->1.91e+11; HX.duty.2.pct 1->3.55e+10; HX.level_setpoint.2.m 1->1.18e+16; HX.temperature_setpoint.2.degC 1->1.18e+16; HX.outflow.3.m3ph 1->1.41e+11; HX.ambient.13.degC 1->1.66e+11

hybrid 773019 (28): TRANSFER_LT_1_VAL 1->7.16e+08; TRANSFER_TT_1_VAL 1.01->1.65e+09; TRANSFER_FT_1_VAL 1.04->1.91e+09; TRANSFER_SC_1_VAL 1.01->9.51e+09; TRANSFER_YC_1_VAL 1.01->2.6e+09; TRANSFER_LC_1_VAL 1->2.08e+16; TRANSFER_TC_1_VAL 1->2.08e+16; TRANSFER_LT_2_VAL 1->1.87e+09; TRANSFER_TT_2_VAL 1->4.05e+08; TRANSFER_SC_2_VAL 1.01->2.79e+09; TRANSFER_YC_2_VAL 1->1.77e+09; TRANSFER_LC_2_VAL 1->2.08e+16; TRANSFER_TC_2_VAL 1->1.52e+17; TRANSFER_LT_11_VAL 1.01->2.42e+09; TRANSFER_TT_11_VAL 1->1.2e+09; TRANSFER_SC_11_VAL 1.03->1.16e+10; TRANSFER_YC_11_VAL 1->1.78e+09; TRANSFER_LC_11_VAL 1->2.08e+16; TRANSFER_TC_11_VAL 1->2.08e+16; TRANSFER_LT_12_VAL 1.02->2.03e+09; TRANSFER_TT_12_VAL 1->5.13e+08; TRANSFER_FT_12_VAL 1.03->2.68e+09; TRANSFER_SC_12_VAL 1->5.89e+09; TRANSFER_YC_12_VAL 1.01->2.82e+09; TRANSFER_LC_12_VAL 1->2.08e+16; TRANSFER_TC_12_VAL 1->2.08e+16; TRANSFER_FT_3_VAL 1->1.05e+10; TRANSFER_TA_13_VAL 1->5.63e+09

hybrid 773020 (16): T_LT_01.PV 1->6.32e+09; T_TT_01.PV 1.01->5.03e+09; T_FT_01.PV 1->3.9e+09; T_SC_01.PV 1->1.07e+10; T_YC_01.PV 1->3.68e+09; T_LC_01.PV 1->2.65e+15; T_TC_01.PV 1->9.29e+15; T_LT_02.PV 1->8.73e+09; T_TT_02.PV 1->8.13e+09; T_FT_02.PV 1->4.98e+09; T_SC_02.PV 1->6.71e+10; T_YC_02.PV 1->9.84e+09; T_LC_02.PV 1->2.65e+15; T_TC_02.PV 1->2.65e+15; T_FT_03.PV 1->4.62e+09; T_TA_13.PV 1->3.64e+10

level_flow 771006 (9): PS.LT.101.PV 1.01->5.82e+11; PS.FT.101.PV 1.01->1.92e+11; PS.SC.101.PV 1.01->4.92e+11; PS.LC.101.PV 1.06->3.05e+10; PS.LT.201.PV 1->2.06e+11; PS.FT.201.PV 1->7.27e+10; PS.SC.201.PV 1->8.85e+11; PS.LC.201.PV 1->2.33e+16; PS.FT.301.PV 1.01->6.27e+11

level_flow 771014 (45): SITE-LT-1_VAL 1.01->9.25e+09; SITE-FT-1_VAL 1.01->4.24e+08; SITE-SC-1_VAL 1->1.69e+10; SITE-LC-1_VAL 1.03->8.03e+08; SITE-LT-2_VAL 1.01->2.06e+09; SITE-SC-2_VAL 1->1.86e+09; SITE-LC-2_VAL 1.01->2.07e+16; SITE-LT-3_VAL 1.01->5.27e+08; SITE-SC-3_VAL 1.03->6.11e+08; SITE-LC-3_VAL 1.01->2.07e+16; SITE-LT-4_VAL 1.01->1.08e+10; SITE-FT-4_VAL 1->2.92e+08; SITE-SC-4_VAL 1->2.38e+10; SITE-LC-4_VAL 1.01->2.07e+16; SITE-LT-11_VAL 1->1.77e+09; SITE-FT-11_VAL 1->7.28e+08; SITE-SC-11_VAL 1->1.43e+09; SITE-LC-11_VAL 1.01->2.07e+16; SITE-LT-12_VAL 1.01->2.36e+09; SITE-FT-12_VAL 1.01->5.77e+08; SITE-SC-12_VAL 1.01->4.23e+08; SITE-LC-12_VAL 1.01->2.14e+17; SITE-LT-13_VAL 1.02->4.61e+08; SITE-FT-13_VAL 1->4.91e+08; SITE-SC-13_VAL 1.01->5.13e+08; SITE-LC-13_VAL 1.01->2.07e+16; SITE-LT-14_VAL 1.01->6.17e+09; SITE-FT-14_VAL 1.02->4.15e+09; SITE-SC-14_VAL 1->3.15e+10; SITE-LC-14_VAL 1.01->2.07e+16; SITE-LT-21_VAL 1.01->2.66e+09; SITE-FT-21_VAL 1.01->3.32e+09; SITE-SC-21_VAL 1.01->1.84e+09; SITE-LC-21_VAL 1.01->2.07e+16; SITE-LT-22_VAL 1.01->4.4e+08; SITE-SC-22_VAL 1.02->1.59e+09; SITE-LC-22_VAL 1.01->2.07e+16; SITE-LT-23_VAL 1.01->5.89e+08; SITE-SC-23_VAL 1.01->4.39e+09; SITE-LC-23_VAL 1.01->2.07e+16; SITE-LT-24_VAL 1->7.21e+08; SITE-FT-24_VAL 1->5.8e+09; SITE-SC-24_VAL 1.01->2.64e+10; SITE-LC-24_VAL 1.01->2.07e+16; SITE-FT-5_VAL 1.02->2.32e+10

level_flow 771020 (23): WTW-level-01-m_VAL 1->1.28e+09; WTW-pump_speed-01-pct_VAL 1->6.5e+09; WTW-level_setpoint-01-m_VAL 1->5.36e+08; WTW-level-02-m_VAL 1.01->1.75e+09; WTW-inflow-02-m3ph_VAL 1.01->1.7e+09; WTW-pump_speed-02-pct_VAL 1.01->1.12e+10; WTW-level_setpoint-02-m_VAL 1.03->1.73e+15; WTW-level-03-m_VAL 1->1.72e+09; WTW-inflow-03-m3ph_VAL 1->1.26e+08; WTW-pump_speed-03-pct_VAL 1.02->9.37e+09; WTW-level_setpoint-03-m_VAL 1.03->1.73e+15; WTW-level-11-m_VAL 1.01->8.18e+09; WTW-pump_speed-11-pct_VAL 1->3.83e+09; WTW-level_setpoint-11-m_VAL 1.03->1.73e+15; WTW-level-12-m_VAL 1.01->1.29e+09; WTW-inflow-12-m3ph_VAL 1->3.98e+09; WTW-pump_speed-12-pct_VAL 1->1.77e+10; WTW-level_setpoint-12-m_VAL 1.03->7.49e+15; WTW-level-13-m_VAL 1.01->1.7e+09; WTW-inflow-13-m3ph_VAL 1.03->3.64e+08; WTW-pump_speed-13-pct_VAL 1->1.21e+10; WTW-level_setpoint-13-m_VAL 1.03->1.73e+15; WTW-outflow-04-m3ph_VAL 1.01->2.81e+09

thermal 772001 (8): UNIT.FT.101.PV 1->1.16e+10; UNIT.TT.101.PV 1.01->1.23e+09; UNIT.YC.101.PV 1.01->1.6e+10; UNIT.TC.101.PV 1->4.64e+15; UNIT.TT.201.PV 1.01->1.69e+09; UNIT.YC.201.PV 1.01->1.44e+10; UNIT.TC.201.PV 1->3.09e+15; UNIT.TA.301.PV 1->1.17e+10

thermal 772004 (27): HT.FT.101.PV 1.08->3.93e+09; HT.TT.101.PV 1.01->1.37e+10; HT.YC.101.PV 1.04->2.46e+11; HT.TC.101.PV 1->5.05e+16; HT.TT.201.PV 1.05->1.07e+10; HT.YC.201.PV 1->1.68e+11; HT.TC.201.PV 1->5.05e+16; HT.TT.301.PV 1.02->3.42e+10; HT.YC.301.PV 1.01->1.84e+11; HT.TC.301.PV 1->5.05e+16; HT.TT.401.PV 1.04->5.94e+09; HT.YC.401.PV 1.03->1.97e+11; HT.TC.401.PV 1->5.05e+16; HT.FT.102.PV 1.06->6.58e+09; HT.TT.102.PV 1->8.48e+09; HT.YC.102.PV 1.01->2.31e+11; HT.TC.102.PV 1->5.05e+16; HT.TT.202.PV 1.01->4.13e+10; HT.YC.202.PV 1.03->1.55e+11; HT.TC.202.PV 1->3.66e+17; HT.TT.302.PV 1->4.8e+09; HT.YC.302.PV 1.03->1.7e+11; HT.TC.302.PV 1->5.05e+16; HT.TT.402.PV 1->3.53e+10; HT.YC.402.PV 1.01->1.64e+11; HT.TC.402.PV 1->5.05e+16; HT.TA.501.PV 1.05->1.79e+11

thermal 772011 (21): UNIT_FT_01_VAL 1->1.58e+11; UNIT_TT_01_VAL 1.01->8.27e+10; UNIT_YC_01_VAL 1->3.23e+11; UNIT_TC_01_VAL 1->2.38e+16; UNIT_TT_02_VAL 1->2.63e+11; UNIT_YC_02_VAL 1->2.87e+11; UNIT_TC_02_VAL 1->2.38e+16; UNIT_TT_03_VAL 1.01->2.27e+11; UNIT_YC_03_VAL 1->2.59e+11; UNIT_TC_03_VAL 1->2.38e+16; UNIT_FT_11_VAL 1->1.41e+11; UNIT_TT_11_VAL 1.01->4.37e+10; UNIT_YC_11_VAL 1->2.41e+11; UNIT_TC_11_VAL 1->2.38e+16; UNIT_TT_12_VAL 1.01->1.02e+11; UNIT_YC_12_VAL 1.01->3.14e+11; UNIT_TC_12_VAL 1->1.31e+17; UNIT_TT_13_VAL 1->1.99e+11; UNIT_YC_13_VAL 1->2.54e+11; UNIT_TC_13_VAL 1->2.38e+16; UNIT_TA_04_VAL 1->9.26e+11

thermal 772015 (31): THERM-FLOW-1-KGPH 1.01->5.9e+10; THERM-TEMPERATURE-1-DEGC 1->7.69e+09; THERM-DUTY-1-PCT 1->1.14e+10; THERM-TEMPERATURE_SETPOINT-1-DEGC 1->4.1e+15; THERM-TEMPERATURE-2-DEGC 1->1.6e+10; THERM-DUTY-2-PCT 1->9.03e+08; THERM-TEMPERATURE_SETPOINT-2-DEGC 1->4.1e+15; THERM-TEMPERATURE-3-DEGC 1->1.56e+10; THERM-DUTY-3-PCT 1.01->1.01e+10; THERM-TEMPERATURE_SETPOINT-3-DEGC 1->4.1e+15; THERM-FLOW-11-KGPH 1->6.34e+10; THERM-TEMPERATURE-11-DEGC 1.01->1.82e+10; THERM-DUTY-11-PCT 1->2.72e+10; THERM-TEMPERATURE_SETPOINT-11-DEGC 1->4.1e+15; THERM-TEMPERATURE-12-DEGC 1->6.78e+09; THERM-DUTY-12-PCT 1->2.27e+09; THERM-TEMPERATURE_SETPOINT-12-DEGC 1->4.1e+15; THERM-TEMPERATURE-13-DEGC 1.01->7.44e+09; THERM-DUTY-13-PCT 1->3.97e+09; THERM-TEMPERATURE_SETPOINT-13-DEGC 1->3.48e+16; THERM-FLOW-21-KGPH 1->6.15e+10; THERM-TEMPERATURE-21-DEGC 1->1.77e+10; THERM-DUTY-21-PCT 1->3.07e+10; THERM-TEMPERATURE_SETPOINT-21-DEGC 1->4.1e+15; THERM-TEMPERATURE-22-DEGC 1->8.47e+09; THERM-DUTY-22-PCT 1->1.24e+10; THERM-TEMPERATURE_SETPOINT-22-DEGC 1->4.1e+15; THERM-TEMPERATURE-23-DEGC 1.01->1.51e+10; THERM-DUTY-23-PCT 1->1.29e+09; THERM-TEMPERATURE_SETPOINT-23-DEGC 1->4.1e+15; THERM-AMBIENT-4-DEGC 1->1.45e+10

thermal 772018 (31): UNIT-FLOW-01-KGPH.PV 1.01->5.18e+11; UNIT-TEMPERATURE-01-DEGC.PV 1->1.54e+11; UNIT-DUTY-01-PCT.PV 1->9.52e+11; UNIT-TEMPERATURE_SETPOINT-01-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-02-DEGC.PV 1->8.66e+10; UNIT-DUTY-02-PCT.PV 1->1.6e+11; UNIT-TEMPERATURE_SETPOINT-02-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-03-DEGC.PV 1->4.41e+10; UNIT-DUTY-03-PCT.PV 1->2.29e+10; UNIT-TEMPERATURE_SETPOINT-03-DEGC.PV 1->1.14e+17; UNIT-FLOW-11-KGPH.PV 1.01->7.95e+11; UNIT-TEMPERATURE-11-DEGC.PV 1->3.25e+11; UNIT-DUTY-11-PCT.PV 1->8.33e+11; UNIT-TEMPERATURE_SETPOINT-11-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-12-DEGC.PV 1->1.38e+11; UNIT-DUTY-12-PCT.PV 1->4.18e+11; UNIT-TEMPERATURE_SETPOINT-12-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-13-DEGC.PV 1->2.04e+11; UNIT-DUTY-13-PCT.PV 1->6.53e+09; UNIT-TEMPERATURE_SETPOINT-13-DEGC.PV 1->9.71e+17; UNIT-FLOW-21-KGPH.PV 1->8.05e+11; UNIT-TEMPERATURE-21-DEGC.PV 1->9.71e+10; UNIT-DUTY-21-PCT.PV 1->9.33e+11; UNIT-TEMPERATURE_SETPOINT-21-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-22-DEGC.PV 1->4.37e+11; UNIT-DUTY-22-PCT.PV 1.01->4.01e+11; UNIT-TEMPERATURE_SETPOINT-22-DEGC.PV 1->1.14e+17; UNIT-TEMPERATURE-23-DEGC.PV 1->2.55e+11; UNIT-DUTY-23-PCT.PV 1->8.5e+10; UNIT-TEMPERATURE_SETPOINT-23-DEGC.PV 1->1.14e+17; UNIT-AMBIENT-04-DEGC.PV 1->4.56e+11

thermal 772020 (40): H.FT.101.PV 1.01->3.13e+10; H.TT.101.PV 1->3.12e+08; H.YC.101.PV 1->2.46e+09; H.TC.101.PV 1->5.25e+15; H.TT.201.PV 1->2.29e+09; H.YC.201.PV 1->4.4e+09; H.TC.201.PV 1->5.25e+15; H.TT.301.PV 1->2.16e+09; H.YC.301.PV 1->8.99e+08; H.TC.301.PV 1->5.25e+15; H.TT.401.PV 1->1.12e+09; H.YC.401.PV 1->3.09e+09; H.TC.401.PV 1->5.25e+15; H.FT.102.PV 1->3.7e+10; H.TT.102.PV 1->1.15e+09; H.YC.102.PV 1->1.94e+09; H.TC.102.PV 1->5.25e+15; H.TT.202.PV 1->7.03e+08; H.YC.202.PV 1->1.84e+09; H.TC.202.PV 1->5.25e+15; H.TT.302.PV 1->1.37e+09; H.YC.302.PV 1.01->2.02e+09; H.TC.302.PV 1->5.25e+15; H.TT.402.PV 1->2.07e+08; H.YC.402.PV 1.01->2.34e+09; H.TC.402.PV 1->5.25e+15; H.FT.103.PV 1.01->2.59e+10; H.TT.103.PV 1.01->8.63e+08; H.YC.103.PV 1.01->6.1e+09; H.TC.103.PV 1->5.25e+15; H.TT.203.PV 1->9.61e+08; H.YC.203.PV 1->1.02e+09; H.TC.203.PV 1->5.25e+15; H.TT.303.PV 1->1.6e+09; H.YC.303.PV 1->2.77e+09; H.TC.303.PV 1->5.25e+15; H.TT.403.PV 1.01->1.36e+09; H.YC.403.PV 1.01->1.1e+09; H.TC.403.PV 1->6.04e+16; H.TA.501.PV 1->4.55e+09

Power has no exploded residual. Seven of the 18 plants are FIT. Eleven
are CHECK.

## Arm `conditioned`

The fix is to leave a still channel out of the live set. A channel is
live when its training standard deviation is at least 1e-6. That floor
was chosen on FIT only. On FIT the largest still-channel standard
deviation is 2.10e-12, and the smallest moving-channel standard deviation
is 0.00404. The champion, ranges, calibration, detrend and budget are
unchanged. `consistency.py` was not modified. The arm lives in
`src/phos/atlas/conditioned.py`.

FIT was scored first. CHECK was scored once after that. On CHECK,
`conditioned` caught 772004, 775018 and 772020, and lost none of the
champion's CHECK catches. 772018 still missed: the replay's loop score
reached 1.06, and eight stronger alerts from the same shift were kept
outside the window. On FIT the catch stayed 40 of 50. `conditioned`
recovered 773015 and lost 772001. On 772001 the champion's catch was an
exploded alert on the faulted still channel, and that alert fell inside
the freeze. The scoreboard counts any kept alert inside the window.

The extra CHECK catches were bought with 13 extra alerts. The 8-per-shift
budget is the same. The total is not.

## Hop re-score

The 18 December kept edges and the 0.02 cutoff were not changed. A
declared link counts when a directed path of 1, 2 or 3 kept edges runs
from the driver to the driven signal. A signal's own lag is not an edge.
Invented edges stay the 18 December count.

| family | declared | found, direct | found, hop | invented | invented per hop found |
|---|---:|---:|---:|---:|---:|
| batch_mix | 481 | 385 | 447 | 3202 | 7.16 |
| hybrid | 680 | 429 | 508 | 4624 | 9.10 |
| level_flow | 640 | 411 | 507 | 5392 | 10.64 |
| power | 395 | 204 | 291 | 1651 | 5.67 |
| thermal | 765 | 510 | 592 | 4235 | 7.15 |
| all | 2961 | 1939 | 2345 | 19104 | 8.15 |

The 18 December totals, 1,939 found and 19,104 invented, reproduced from
the same maps. The noise conclusion in `FINDINGS.md` section 20 still
holds: 19,104 is more than twice 2,345.

## Under-threshold misses

Sixteen of the 20 misses stayed below loop score 1 on every tampered
signal. Four did not: 771007 at 1.37, 773015 and 773019 with exploded
scores, and 772020 at 7.71 and 8.13. Those four are not put in either
class.

| family | seed | genome | change | noise | class |
|---|---:|---|---:|---:|---|
| batch_mix | 775001 | freeze | 3.00 | 3.00 | small in noise |
| thermal | 772002 | replay | 37.77 | 71.12 | small in noise |
| level_flow | 771003 | freeze | 0.180 | 0.777 | small in noise |
| thermal | 772004 | swap | 0.341 | 2.92 | small in noise |
| hybrid | 773005 | replay | 0.234 | 0.261 | small in noise |
| thermal | 772006 | replay | 32.29 | 57.25 | small in noise |
| hybrid | 773008 | freeze | 0.015 | 0.095 | small in noise |
| thermal | 772008 | swap | 2.16 | 11.42 | small in noise |
| hybrid | 773009 | replay | 0.020 | 0.022 | small in noise |
| thermal | 772009 | freeze | 10.48 | 21.89 | small in noise |
| thermal | 772010 | replay | 666.86 | 666.30 | large but under-scored |
| thermal | 772013 | freeze | 2.81 | 10.58 | small in noise |
| thermal | 772017 | freeze | 1.54 | 1.98 | small in noise |
| batch_mix | 775018 | replay | 3.00 | 3.00 | small in noise |
| level_flow | 771018 | swap | 1.02 | 10.22 | small in noise |
| thermal | 772018 | replay | 36.41 | 100.63 | small in noise |

`max_change` is the largest absolute change the tamper made to a tampered
signal. For a swap, the larger of the two is used. `noise` is three times
the median absolute deviation of that signal on the quiet fit. 772010
clears that noise by 0.56.

Each plant was rebuilt as the scoreboard rebuilt it. The champion was fit
on the quiet 8-hour run. Residual diagnosis read all 100 plants, including
CHECK, because the exploded count is required across all 100 and because
772004 and 772018 were named before the split. The `conditioned` floor
used FIT spreads only.

These are the generator's own plants. Nothing here is held-out. The HAI
figures do not move. The CHECK catch of 43 of 50 is development only, and
it spent 13 more alerts than the champion.

Reproduce the diagnosis with `uv run python scripts/diagnosis.py`.
Reproduce the FIT score with `uv run python scripts/score_conditioned.py fit`.
Reproduce the CHECK score with `uv run python scripts/score_conditioned.py check`.
