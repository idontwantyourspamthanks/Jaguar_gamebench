; Tom GPU 4bpp ST-planar -> Jaguar-chunky converter ($F03000)
; Parameters in DRAM:
;   $0050E0 = ST_PHYSBASE (source 32,000-byte 4bpp interleaved planar)
;   $0050E4 = JAG_FB      (dest 32,000-byte 4bpp chunky)
;   $0050E8 = LUT_FLAG    (0 = build LUT at $F03200, 1 = ready)

	.gpu
	.org	$F03000

LUT_BASE	equ	$F03200		; 256 x 4 = 1024 bytes ($F03200..$F035FF)
LUT_FLAG	equ	$0050E8		; DRAM flag (zeroed by main.s at boot)

start:
	; Build 256-entry 32-bit LUT in GPU SRAM on first invocation
	movei	#LUT_FLAG,r0
	load	(r0),r1
	cmpq	#0,r1
	movei	#lut_ok,r15
	jump	ne,(r15)
	nop

	movei	#LUT_BASE,r10
	moveq	#0,r2			; byte 0..255
	movei	#256,r8
	movei	#lut_byte_loop,r9
	moveq	#1,r7
lut_byte_loop:
	move	r2,r5
	moveq	#0,r3			; output long
	moveq	#8,r4			; bit count
lut_bit_loop:
	shlq	#4,r3
	btst	#7,r5
	jr	eq,lut_bit0
	nop
	or	r7,r3
lut_bit0:
	shlq	#1,r5
	subq	#1,r4
	jr	ne,lut_bit_loop
	nop
	store	r3,(r10)
	addq	#4,r10
	addq	#1,r2
	cmp	r8,r2
	jump	ne,(r9)
	nop

	moveq	#1,r1
	store	r1,(r0)

lut_ok:
	movei	#$F00004,r0
	load	(r0),r22
	movei	#$07FF,r1
	and	r1,r22			; r22 = start VC (half-lines)

	movei	#$0050E0,r0
	load	(r0),r11		; r11 = src (phrase-aligned)
	addq	#4,r0
	load	(r0),r13		; r13 = dst (phrase-aligned)
	movei	#$F02118,r23		; G_HIDATA

	movei	#LUT_BASE,r10
	movei	#$FF,r14
	movei	#4000,r20
	movei	#loop,r21

loop:
	loadp	(r11),r2		; r2 = low long (planes 2,3), G_HIDATA = high long (planes 0,1)
	load	(r23),r1		; r1 = [p0_hi, p0_lo, p1_hi, p1_lo]
	or	r2,r2			; sync external loadp

	; --- High bytes (first 8 pixels) ---
	move	r1,r3
	move	r1,r4
	shrq	#24,r3			; b0
	shrq	#8,r4
	and	r14,r4			; b1

	move	r2,r5
	move	r2,r6
	shrq	#24,r5			; b2
	shrq	#8,r6
	and	r14,r6			; b3

	shlq	#2,r3
	shlq	#2,r4
	shlq	#2,r5
	shlq	#2,r6
	add	r10,r3
	add	r10,r4
	add	r10,r5
	add	r10,r6

	load	(r3),r3			; p0
	load	(r4),r4			; p1
	load	(r5),r5			; p2
	load	(r6),r6			; p3
	shlq	#1,r4
	shlq	#2,r5
	shlq	#3,r6
	or	r4,r3
	or	r5,r3
	or	r6,r3
	store	r3,(r23)		; high long (first 8 pixels) -> G_HIDATA

	; --- Low bytes (next 8 pixels) ---
	move	r1,r3
	shrq	#16,r3
	and	r14,r3			; b0
	and	r14,r1			; b1

	move	r2,r5
	shrq	#16,r5
	and	r14,r5			; b2
	and	r14,r2			; b3

	shlq	#2,r3
	shlq	#2,r1
	shlq	#2,r5
	shlq	#2,r2
	add	r10,r3
	add	r10,r1
	add	r10,r5
	add	r10,r2

	load	(r3),r3			; p0
	load	(r1),r4			; p1
	load	(r5),r5			; p2
	load	(r2),r6			; p3
	shlq	#1,r4
	shlq	#2,r5
	shlq	#3,r6
	or	r4,r3
	or	r5,r3
	or	r6,r3
	storep	r3,(r13)		; 64-bit phrase store [G_HIDATA | r3]

	addq	#8,r13
	addq	#8,r11
	subq	#1,r20
	jump	ne,(r21)
	nop

	; Record Tom GPU p2c duration in half-lines ($00517C)
	movei	#$F00004,r0
	load	(r0),r1
	movei	#$07FF,r2
	and	r2,r1
	sub	r22,r1
	jr	pl,.vc_ok
	nop
	movei	#525,r2
	add	r2,r1
.vc_ok:
	movei	#$00517C,r0
	store	r1,(r0)

	; Halt Tom GPU cleanly
	moveq	#0,r0
	movei	#$F02114,r1
	store	r0,(r1)
halt:
	jr	halt
	nop
