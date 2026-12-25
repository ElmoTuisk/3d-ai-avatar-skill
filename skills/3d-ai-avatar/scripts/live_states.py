"""The faces that are rendered once and then laid over the moving face in the browser. Names and values are those of perform_core.perform()."""

ZERO = ("jaw pucker funnel together stretch corners lower_lip upper_lip bite tongue_tip seal smile cheeks brows lip_play blink gaze_x gaze_y yaw nod_down roll").split()
_S = {"smile": .12, "cheeks": .08}
STATES = {
    "rest": _S,
    "A": dict(_S, jaw=.312, stretch=.34, corners=.11, lower_lip=.05, upper_lip=.09, brows=.2),
    "E": dict(_S, jaw=.20, stretch=.30, corners=.15, lower_lip=.11, upper_lip=.10),
    "I": dict(_S, jaw=.105, stretch=.54, corners=.21, lower_lip=.12, upper_lip=.09, brows=.1),
    "O": dict(jaw=.20, pucker=.54, funnel=.30, together=.085, upper_lip=.02),
    "U": dict(jaw=.105, pucker=.80, funnel=.12, together=.066),
    "M": dict(_S, jaw=.10, seal=1, blink=1),
    "F": dict(_S, jaw=.07, bite=.42, upper_lip=.13, blink=.5),
    "smile": dict(smile=.35, cheeks=.30),
    "smile_open": dict(jaw=.15, stretch=.22, corners=.13, lower_lip=.10, upper_lip=.10, smile=.40, cheeks=.28, brows=.12),
}
INSIDE = ["A", "E", "I", "O", "U", "smile_open"]      # faces whose teeth and tongue are rendered once more without the lips in front
TRUTH = {                                             # finished pictures from the renderer: the page must look the same in these poses
    "truth_rest": _S,
    "truth_talk": dict(_S, jaw=.24, stretch=.30, corners=.12, lower_lip=.08, upper_lip=.10, tongue_tip=.3, brows=.08, yaw=3.5, nod_down=2, roll=1.5, gaze_x=2, gaze_y=.5),
    "truth_blink": dict(_S, blink=1, yaw=-2, seal=1, jaw=.1),
}


def full(d):
    return {k: float(d.get(k, 0)) for k in ZERO}
