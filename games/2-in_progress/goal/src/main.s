	; goal - Atari Jaguar starter 68000 entry ($802000)
	; Remember: JOYSTICK ($F14000) bit 8 = 1 unmutes audio on real hardware.
	.68000
	.text
start:
	bra.s	start
