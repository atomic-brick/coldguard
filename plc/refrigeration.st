(* ColdGuard OpenPLC tier: a refrigerated case controller in IEC 61131-3 Structured Text.

   Same parameters, on the same Modbus holding registers, as ColdGuard's emulated EKC/XR controllers
   (coldguard/protocols/registers.py), so the gateway, the watchdog and the checks talk to it unchanged.
   Temperatures are signed 16-bit, scaled by 10.

     %QW0  setpoint x10        %QW5  alarm high x10        %QW100 reported air x10   (read only)
     %QW1  differential x10    %QW6  alarm delay min       %QW101 state 0 cooling 1 defrost 2 drip 3 off
     %QW2  defrost interval    %QW7  alarm enabled 0/1     %QW102 alarm active 0/1
     %QW3  defrost max min     %QW8  restart delay min     %QW103 compressor 0/1
     %QW4  defrost term x10    %QW9  start defrost (1)     %QW104 defrost heater 0/1

   Hardware-in-the-loop: there is no real fridge, so a plant model (coldguard/sim/plc.py, ColdGuard's thermal
   model) writes what the sensors would read, plus its clock, and the program echoes the clock once it has
   scanned them. The controller logic runs on simulated time, so a demo can run faster than real time.
     %QW110 air temperature x10   %QW111 evaporator temperature x10   %QW112 plant clock, s (wraps at 65536)
     %QW105 plant clock as last seen by the program
   Commissioning values written once at start: %QW113 drip time min, %QW114 alarm hold-off after defrost min,
   %QW116 minutes since the last defrost at start; then %QW115 := 1 resets the program's timers and state.

   The logic mirrors coldguard/sim/controller.py (CaseController.tick). *)

PROGRAM refrigeration
  VAR
    setpoint AT %QW0 : INT;
    diff AT %QW1 : INT;
    defrost_interval AT %QW2 : INT;
    defrost_max AT %QW3 : INT;
    defrost_term AT %QW4 : INT;
    alarm_high AT %QW5 : INT;
    alarm_delay AT %QW6 : INT;
    alarm_enabled AT %QW7 : INT;
    restart_delay AT %QW8 : INT;
    cmd_defrost AT %QW9 : INT;
    reported_air AT %QW100 : INT;
    state AT %QW101 : INT;
    alarm_active AT %QW102 : INT;
    compressor AT %QW103 : INT;
    heater AT %QW104 : INT;
    clock_seen AT %QW105 : UINT;
    plant_air AT %QW110 : INT;
    plant_wall AT %QW111 : INT;
    plant_clock AT %QW112 : UINT;
    drip_min AT %QW113 : INT;
    alarm_after_defrost AT %QW114 : INT;
    commission AT %QW115 : INT;
    start_since_defrost AT %QW116 : INT;
  END_VAR
  VAR
    started : BOOL := FALSE;
    last_clock : UINT := 0;
    step_s : DINT := 0;
    since_defrost : DINT := 0;
    in_state : DINT := 0;
    off_since : DINT := 1000000;
    above_alarm : DINT := 0;
    since_defrost_end : DINT := 1000000;
    forced : BOOL := FALSE;
    want : BOOL := FALSE;
    recovering : BOOL := FALSE;
  END_VAR

  (* commissioning: start from a known state *)
  IF commission = 1 THEN
    state := 0;
    in_state := 0;
    since_defrost := INT_TO_DINT(start_since_defrost) * 60;
    off_since := 1000000;
    above_alarm := 0;
    since_defrost_end := 1000000;
    forced := FALSE;
    cmd_defrost := 0;
    compressor := 0;
    heater := 0;
    alarm_active := 0;
    started := FALSE;
    commission := 0;
  END_IF;

  (* simulated seconds since the last scan that saw a new plant clock *)
  IF NOT started THEN
    last_clock := plant_clock;
    started := TRUE;
  END_IF;
  step_s := UINT_TO_DINT(plant_clock) - UINT_TO_DINT(last_clock);
  IF step_s < 0 THEN
    step_s := step_s + 65536;
  END_IF;
  last_clock := plant_clock;

  IF step_s > 0 THEN
    since_defrost := since_defrost + step_s;
    in_state := in_state + step_s;
    since_defrost_end := since_defrost_end + step_s;

    IF cmd_defrost = 1 THEN
      forced := TRUE;
      cmd_defrost := 0;
    END_IF;

    (* state machine: cooling -> defrost -> drip -> cooling *)
    IF state = 0 OR state = 3 THEN
      IF (defrost_interval > 0 AND since_defrost >= INT_TO_DINT(defrost_interval) * 60) OR forced THEN
        state := 1;
        in_state := 0;
        forced := FALSE;
        since_defrost := 0;
      END_IF;
    ELSIF state = 1 THEN
      IF plant_wall >= defrost_term OR in_state >= INT_TO_DINT(defrost_max) * 60 THEN
        state := 2;
        in_state := 0;
      END_IF;
    ELSIF state = 2 THEN
      IF in_state >= INT_TO_DINT(drip_min) * 60 THEN
        state := 0;
        in_state := 0;
        since_defrost_end := 0;
      END_IF;
    END_IF;

    (* thermostat with differential and a minimum compressor off time *)
    IF state = 0 THEN
      want := (plant_air > setpoint + diff / 2) OR (compressor = 1 AND plant_air > setpoint - diff / 2);
      IF want AND compressor = 0 AND off_since < INT_TO_DINT(restart_delay) * 60 THEN
        want := FALSE;
      END_IF;
    ELSE
      want := FALSE;
    END_IF;
    IF compressor = 1 AND NOT want THEN
      off_since := 0;
    ELSIF NOT want THEN
      off_since := off_since + step_s;
    END_IF;
    IF want THEN
      compressor := 1;
    ELSE
      compressor := 0;
    END_IF;
    IF state = 1 THEN
      heater := 1;
    ELSE
      heater := 0;
    END_IF;

    (* high-temperature alarm, held off during and just after a defrost *)
    recovering := state = 1 OR state = 2 OR since_defrost_end < INT_TO_DINT(alarm_after_defrost) * 60;
    IF plant_air > alarm_high AND NOT recovering THEN
      above_alarm := above_alarm + step_s;
    ELSE
      above_alarm := 0;
    END_IF;
    IF alarm_enabled <> 0 AND above_alarm >= INT_TO_DINT(alarm_delay) * 60 THEN
      alarm_active := 1;
    ELSE
      alarm_active := 0;
    END_IF;
  END_IF;

  reported_air := plant_air;
  clock_seen := plant_clock;
END_PROGRAM


CONFIGURATION Config0
  RESOURCE Res0 ON PLC
    TASK task0(INTERVAL := T#10ms, PRIORITY := 0);
    PROGRAM instance0 WITH task0 : refrigeration;
  END_RESOURCE
END_CONFIGURATION
