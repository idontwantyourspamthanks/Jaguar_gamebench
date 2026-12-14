; Tom GPU 4bpp ST-planar -> Jaguar-chunky converter ($F03000)
; Parameters in DRAM:
;   $0050E0 = ST_PHYSBASE (source 32,000-byte 4bpp interleaved planar)
;   $0050E4 = JAG_FB      (dest 32,000-byte 4bpp chunky)
;   $0050E8 = LUT_FLAG    (0 = build LUT at $F03200, 1 = ready)

	.gpu
	.org	$F03000

LUT_BASE	equ	$F03800		; 256 x 4 = 1024 bytes ($F03800..$F03BFF)
LINE_BUF	equ	$F03C00		; 21 tiles * 16 bytes = 336 bytes ($F03C00..$F03D4F)
LUT_FLAG	equ	$0050E8		; DRAM flag (zeroed by main.s at boot)

GPU_PITCH_EN	equ	$005190		; 1 = render Amiga pitch, 0 = skip
GPU_PITCH_FB	equ	$005194		; $0A0000
GPU_PITCH_X	equ	$005198		; 0..1040
GPU_PITCH_Y	equ	$00519C		; 0..1416
GPU_PITCH_MAP	equ	$0051A0		; ROM ptr to tilemap
GPU_PITCH_TILES	equ	$0051A4		; ROM ptr to 8bpp tiles
PERF_PITCH_HL	equ	$0051A8		; half-line duration of pitch pass
GPU_PITCH_STRIDE equ	$0051AC		; map_w * 2 bytes per tilemap row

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
	or	r13,r13			; sync external loads
	movei	#$F02118,r23		; G_HIDATA

	movei	#LUT_BASE,r10
	movei	#$FF,r14
	movei	#4000,r20
	movei	#loop,r21

loop:
	load	(r11),r1		; r1 = [p0_hi, p0_lo, p1_hi, p1_lo]
	addq	#4,r11
	load	(r11),r2		; r2 = [p2_hi, p2_lo, p3_hi, p3_lo]
	addq	#4,r11
	or	r2,r2			; sync external loads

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
	store	r3,(r13)		; high long (first 8 pixels)
	addq	#4,r13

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
	store	r3,(r13)		; low long (next 8 pixels)
	addq	#4,r13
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

	; --- Optional Pass 2: Amiga 8-bit chunky pitch tile renderer ---
	movei	#GPU_PITCH_EN,r0
	load	(r0),r1
	cmpq	#0,r1
	movei	#gpu_halt,r15
	jump	eq,(r15)
	nop

	movei	#$F00004,r0
	load	(r0),r22
	movei	#$07FF,r1
	and	r1,r22			; r22 = start VC for pitch pass

	movei	#GPU_PITCH_FB,r0
	load	(r0),r10		; r10 = dst fb ($0A0000)
	addq	#4,r0
	load	(r0),r14		; r14 = amiga_x
	addq	#4,r0
	load	(r0),r11		; r11 = amiga_y (world_y)
	addq	#4,r0
	load	(r0),r12		; r12 = map_base
	addq	#4,r0
	load	(r0),r13		; r13 = tiles_base
	or	r13,r13			; sync external loads

	; Precompute tile_x0*2, LINE_BUF+word_off, and shift amounts
	move	r14,r0
	shrq	#4,r0
	shlq	#1,r0			; tile_x0 * 2 (byte offset in map row)
	moveq	#15,r1
	and	r1,r14			; r14 = sub_x (0..15)
	move	r14,r2
	shrq	#2,r2
	shlq	#2,r2			; word_off = (sub_x >> 2) << 2
	movei	#LINE_BUF,r20
	move	r20,r15
	add	r2,r15			; r15 = LINE_BUF + word_off

	moveq	#3,r25
	and	r14,r25
	shlq	#3,r25			; r25 = byte_shift = (sub_x & 3) * 8
	moveq	#0,r16
	sub	r25,r16			; r16 = lshift = -byte_shift
	movei	#32,r17
	sub	r25,r17			; r17 = rshift = 32 - byte_shift
	move	r0,r14			; r14 = tile_x0 * 2

	movei	#GPU_PITCH_STRIDE,r0
	load	(r0),r19
	or	r19,r19			; tilemap stride in bytes (map_w * 2)
	movei	#200,r18		; 200 scanlines
	movei	#pitch_row_loop,r24

pitch_row_loop:
	; map_row = map_base + (world_y >> 4) * 170 + tile_x0 * 2
	move	r11,r0
	shrq	#4,r0
	mult	r19,r0
	add	r12,r0
	add	r14,r0			; r0 = map_row

	moveq	#15,r1
	and	r11,r1
	shlq	#4,r1			; r1 = (world_y & 15) * 16 (row offset in tile)

	move	r20,r2			; r2 = LINE_BUF write ptr
	moveq	#21,r3			; 21 tiles across (336 px)
	movei	#pitch_tile_loop,r21

pitch_tile_loop:
	loadw	(r0),r4			; r4 = tile_idx (ROM)
	addq	#2,r0
	or	r4,r4			; sync external load
	shlq	#8,r4
	add	r1,r4
	add	r13,r4			; r4 = tile_ptr (phrase-aligned in ROM)

	load	(r4),r5			; bytes 0..3 (ROM)
	addq	#4,r4
	load	(r4),r6			; bytes 4..7 (ROM)
	addq	#4,r4
	or	r6,r6			; sync external loads
	store	r5,(r2)			; 32-bit store to GPU SRAM
	addq	#4,r2
	store	r6,(r2)
	addq	#4,r2

	load	(r4),r5			; bytes 8..11 (ROM)
	addq	#4,r4
	load	(r4),r6			; bytes 12..15 (ROM)
	or	r6,r6			; sync external loads
	store	r5,(r2)
	addq	#4,r2
	store	r6,(r2)
	addq	#4,r2

	subq	#1,r3
	jump	ne,(r21)
	nop

	; Copy 40 phrases (320 bytes) from LINE_BUF+word_off -> pitch_fb
	move	r15,r2			; r2 = src in LINE_BUF
	movei	#40,r3
	cmpq	#0,r25
	movei	#pitch_shift_setup,r21
	jump	ne,(r21)
	nop

	movei	#pitch_copy_aligned,r21
pitch_copy_aligned:
	load	(r2),r4
	addq	#4,r2
	load	(r2),r5
	addq	#4,r2
	store	r4,(r10)
	addq	#4,r10
	store	r5,(r10)
	addq	#4,r10
	subq	#1,r3
	jump	ne,(r21)
	nop
	movei	#pitch_row_next,r21
	jump	(r21)
	nop

pitch_shift_setup:
	load	(r2),r4			; r4 = prev
	addq	#4,r2
	movei	#pitch_copy_shifted,r21
pitch_copy_shifted:
	load	(r2),r5			; r5 = next
	addq	#4,r2
	move	r4,r6
	move	r5,r7
	sh	r16,r6			; prev << byte_shift
	sh	r17,r7			; next >> (32 - byte_shift)
	or	r7,r6			; r6 = out_hi
	move	r5,r4			; prev = next

	load	(r2),r5			; r5 = next
	addq	#4,r2
	move	r4,r8
	move	r5,r7
	sh	r16,r8			; prev << byte_shift
	sh	r17,r7			; next >> (32 - byte_shift)
	or	r7,r8			; r8 = out_lo
	move	r5,r4			; prev = next

	store	r6,(r10)
	addq	#4,r10
	store	r8,(r10)
	addq	#4,r10
	subq	#1,r3
	jump	ne,(r21)
	nop

pitch_row_next:
	addq	#1,r11			; world_y++
	subq	#1,r18
	jump	ne,(r24)
	nop

	; Record pitch render duration in half-lines ($0051A8)
	movei	#$F00004,r0
	load	(r0),r1
	movei	#$07FF,r2
	and	r2,r1
	sub	r22,r1
	jr	pl,.pvc_ok
	nop
	movei	#525,r2
	add	r2,r1
.pvc_ok:
	movei	#PERF_PITCH_HL,r0
	store	r1,(r0)

gpu_halt:
	; Halt Tom GPU cleanly
	moveq	#0,r0
	movei	#$F02114,r1
	store	r0,(r1)
halt:
	jr	halt
	nop
