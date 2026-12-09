"""Calibration checks for the benchmark-derived thermal model and the emulated controller."""

from coldguard.sim import thermal
from coldguard.sim.controller import EKC202, XR60CX, CaseController, Config


def run(ctl: CaseController, minutes: float, dt: float = 10.0) -> None:
    for _ in range(int(minutes * 60 / dt)):
        ctl.tick(dt)


def make(kind="chiller", setpoint=3.0, **cfg):
    p = thermal.PRESETS[kind]
    return CaseController("u1", 1, EKC202, p, Config(setpoint_c=setpoint, defrost_interval_min=0, **cfg))


def test_normal_operation_holds_setpoint():
    ctl = make()
    run(ctl, 180)
    assert 1.0 < ctl.true_air_c < 6.0, ctl.true_air_c
    assert 1.0 < ctl.goods_c < 6.0


def test_stopping_cooling_only_reaches_ambient():
    """Research finding: cutting cooling takes a case to room temperature, not to 50°C."""
    ctl = make()
    run(ctl, 60)
    ctl.set_param("setpoint_c", 40.0)   # thermostat never calls for cooling
    run(ctl, 12 * 60)
    assert 20.0 < ctl.true_air_c < 23.0, ctl.true_air_c


def test_indefinite_defrost_reaches_about_50c():
    """Research finding: ~50°C needs the defrost heaters kept running: termination raised to the
    controller's ceiling and defrost re-triggered (the prosecutor described defrosts that never ended)."""
    ctl = CaseController("u1", 1, XR60CX, thermal.CHILLER, Config(setpoint_c=3.0, defrost_interval_min=0))
    run(ctl, 60)
    ctl.set_param("defrost_term_c", 50.0)
    ctl.set_param("defrost_max_min", 255)
    for _ in range(6 * 60):
        if ctl.state != "defrost":
            ctl.start_defrost()
        run(ctl, 1)
    # Model plateau ~40°C at 22°C room; press reported ~50°C. Not tuned to fit (see README limits).
    assert 38.0 < ctl.true_air_c < 52.0, ctl.true_air_c
    assert ctl.goods_c > 35.0


def test_termination_ceiling_is_the_controllers_own():
    ctl = make()
    try:
        ctl.set_param("defrost_term_c", 50.0)   # EKC 202-style range ends at 25°C
        raise AssertionError("expected ValueError")
    except ValueError:
        pass


def test_normal_defrost_terminates_and_recovers():
    ctl = make()
    run(ctl, 60)
    ctl.start_defrost()
    run(ctl, 1)
    assert ctl.state == "defrost"
    run(ctl, 90)
    assert ctl.state == "cooling"
    assert ctl.true_air_c < 8.0


def test_alarm_can_be_silenced_like_the_real_attacks():
    ctl = make(alarm_delay_min=5)
    run(ctl, 30)
    ctl.set_param("alarm_enabled", False)
    ctl.set_param("setpoint_c", 40.0)
    run(ctl, 120)
    assert ctl.true_air_c > 15.0
    assert not ctl.alarm_active


def test_denial_of_view_hides_true_temperature():
    ctl = make()
    run(ctl, 30)
    ctl.report_override = 3.0
    ctl.set_param("setpoint_c", 40.0)
    run(ctl, 180)
    assert ctl.reported_air_c == 3.0 and ctl.true_air_c > 15.0


def test_setpoint_ceiling_is_the_controllers_own():
    ctl = make()
    ctl.set_param("setpoint_c", 50.0)   # allowed by EKC 202-style ceiling: the attack value
    try:
        ctl.set_param("setpoint_c", 51.0)
        raise AssertionError("expected ValueError")
    except ValueError:
        pass
