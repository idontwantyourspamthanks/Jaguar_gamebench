; Jerry DSP Audio Driver ($F1B000) - Goal! ST GOAL.SFX 4-bit nibble PCM sequence player
; Bank 0: I2S ISR (20,774 Hz at SCLK=19)
; Bank 1: Main sequencer & DRAM mailbox poller (polls internal SRAM DSP_WAKE_FLAG)

	.dsp
	.org	$F1B000

; --- DRAM Mailbox (32-bit aligned, shared with 68000) ---
MAIL_SFX_STATUS	equ	$0050C0		; DSP writes 1=playing, 0=stopped
MAIL_SFX_GEN	equ	$0050F0		; 68000 increments on start/stop
MAIL_SFX_BASE	equ	$0050F4		; uncompressed GOAL.SFX base ($EACB8)
MAIL_SFX_TAB	equ	$0050F8		; sample offset table ptr ($EACBC)
MAIL_SFX_SEQ	equ	$0050FC		; sequence word ptr ($EACD4), or 0=stop
MAIL_YM_REGS	equ	$005140		; 16 bytes: YM2149 shadow regs 0..15
MAIL_YM_ACTIVE	equ	$005150		; long: 1=YM2149 synth active, 0=stopped

; --- Hardware Registers ---
D_FLAGS		equ	$F1A100
LTXD		equ	$F1A148
RTXD		equ	$F1A14C

; --- DSP Local SRAM State ($F1C800+, 32-bit load/store ONLY) ---
DSP_WAKE_FLAG	equ	$F1C800
CUR_PTR		equ	$F1C804
CUR_NIBBLES	equ	$F1C808
CUR_NIB_HALF	equ	$F1C80C
CUR_STEP	equ	$F1C810
CUR_PHASE	equ	$F1C814
CUR_OUT		equ	$F1C818
CUR_PLAYING	equ	$F1C81C
SMOOTH_Y	equ	$F1C820
LAST_GEN	equ	$F1C824
SEQ_PTR		equ	$F1C828
SEQ_START	equ	$F1C82C
OVERRIDE_DATA	equ	$F1C830
ISR_TICK	equ	$F1C834
DC_AVG		equ	$F1C838
REPEAT_CNT	equ	$F1C83C
YM_ACTIVE	equ	$F1C840
YM_PER_A	equ	$F1C844
YM_PER_B	equ	$F1C848
YM_PER_C	equ	$F1C84C
YM_PER_N	equ	$F1C850
YM_MIX		equ	$F1C854
YM_VOL_A	equ	$F1C858
YM_VOL_B	equ	$F1C85C
YM_VOL_C	equ	$F1C860
YM_CNT_A	equ	$F1C864
YM_CNT_B	equ	$F1C868
YM_CNT_C	equ	$F1C86C
YM_CNT_N	equ	$F1C870
YM_OUT_A	equ	$F1C874
YM_OUT_B	equ	$F1C878
YM_OUT_C	equ	$F1C87C
YM_LFSR		equ	$F1C880

; --- Vectors (16 bytes for CPU int -> vec_i2s at exact offset +$10 = $F1B010) ---
vec_cpu:
	movei	#dsp_main,r0
	jump	(r0)
	nop
	nop
	nop
	nop

vec_i2s:
	movei	#i2s_isr,r0
	jump	(r0)
	nop

; ---------------------------------------------------------------------------
; dsp_main (Bank 1)
; ---------------------------------------------------------------------------
dsp_main:
	; Init Bank 0 stack pointer before switching to Bank 1
	movei	#$F1CF80,r31

	; Switch to Bank 1 (REGPAGE=bit 14 = $4000) + enable I2S (bit 5 = $0020), DMAEN=0
	movei	#D_FLAGS,r0
	movei	#$00004020,r1
	store	r1,(r0)
	nop
	nop

	; Init Bank 1 stack pointer
	movei	#$F1CE80,r31

	; Zero DSP SRAM state ($F1C800..$F1C880)
	movei	#DSP_WAKE_FLAG,r0
	moveq	#0,r1
	movei	#33,r2
.clr_sram:
	store	r1,(r0)
	addq	#4,r0
	subq	#1,r2
	jr	ne,.clr_sram
	nop
	movei	#YM_LFSR,r0
	moveq	#1,r1
	store	r1,(r0)

main_loop:
	; Poll internal SRAM DSP_WAKE_FLAG (zero DRAM bus polling)
	movei	#DSP_WAKE_FLAG,r0
.wait_wake:
	load	(r0),r1
	cmpq	#0,r1
	jr	eq,.wait_wake
	nop
	moveq	#0,r1
	store	r1,(r0)

	; 0. Poll YM2149 shadow registers if MAIL_YM_ACTIVE != 0
	movei	#MAIL_YM_ACTIVE,r2
	load	(r2),r3
	movei	#YM_ACTIVE,r4
	store	r3,(r4)
	cmpq	#0,r3
	movei	#.ym_skip_poll,r15
	jump	eq,(r15)
	nop

	movei	#MAIL_YM_REGS,r2
	load	(r2),r4			; r4 = [reg0 | reg1 | reg2 | reg3]
	addq	#4,r2
	load	(r2),r5			; r5 = [reg4 | reg5 | reg6 | reg7]
	addq	#4,r2
	load	(r2),r6			; r6 = [reg8 | reg9 | reg10 | reg11]
	or	r6,r6

	; Channel A period: ((reg1 & $0F) << 8) | reg0, clamp >= 12, << 8
	move	r4,r7
	shrq	#24,r7			; reg0
	move	r4,r8
	shrq	#16,r8
	moveq	#$0F,r9
	and	r9,r8			; reg1 & $0F
	shlq	#8,r8
	or	r8,r7
	moveq	#12,r10
	cmp	r10,r7
	jr	pl,.ym_pa_ok
	nop
	move	r10,r7
.ym_pa_ok:
	shlq	#8,r7
	movei	#YM_PER_A,r11
	store	r7,(r11)

	; Channel B period: ((reg3 & $0F) << 8) | reg2, clamp >= 12, << 8
	move	r4,r7
	shrq	#8,r7
	movei	#$FF,r12
	and	r12,r7			; reg2
	move	r4,r8
	and	r9,r8			; reg3 & $0F
	shlq	#8,r8
	or	r8,r7
	cmp	r10,r7
	jr	pl,.ym_pb_ok
	nop
	move	r10,r7
.ym_pb_ok:
	shlq	#8,r7
	movei	#YM_PER_B,r11
	store	r7,(r11)

	; Channel C period: ((reg5 & $0F) << 8) | reg4, clamp >= 12, << 8
	move	r5,r7
	shrq	#24,r7			; reg4
	move	r5,r8
	shrq	#16,r8
	and	r9,r8			; reg5 & $0F
	shlq	#8,r8
	or	r8,r7
	cmp	r10,r7
	jr	pl,.ym_pc_ok
	nop
	move	r10,r7
.ym_pc_ok:
	shlq	#8,r7
	movei	#YM_PER_C,r11
	store	r7,(r11)

	; Noise period: reg6 & $1F, clamp >= 1, << 8
	move	r5,r7
	shrq	#8,r7
	moveq	#$1F,r10
	and	r10,r7
	cmpq	#1,r7
	jr	pl,.ym_pn_ok
	nop
	moveq	#1,r7
.ym_pn_ok:
	shlq	#8,r7
	movei	#YM_PER_N,r11
	store	r7,(r11)

	; Mixer: reg7 & $3F
	movei	#$3F,r10
	and	r10,r5
	movei	#YM_MIX,r11
	store	r5,(r11)

	; Volumes A, B, C: reg8..10 & $0F
	move	r6,r7
	shrq	#24,r7
	and	r9,r7
	movei	#YM_VOL_A,r11
	store	r7,(r11)
	move	r6,r7
	shrq	#16,r7
	and	r9,r7
	movei	#YM_VOL_B,r11
	store	r7,(r11)
	move	r6,r7
	shrq	#8,r7
	and	r9,r7
	movei	#YM_VOL_C,r11
	store	r7,(r11)
.ym_skip_poll:

	; 1. Check DRAM MAIL_SFX_GEN for new start/stop command
	movei	#MAIL_SFX_GEN,r2
	load	(r2),r3
	movei	#LAST_GEN,r4
	load	(r4),r5
	cmp	r3,r5
	movei	#chk_seq,r15
	jump	eq,(r15)
	nop

	store	r3,(r4)			; LAST_GEN = new gen
	movei	#MAIL_SFX_SEQ,r6
	load	(r6),r7
	or	r7,r7			; sync external load
	cmpq	#0,r7
	movei	#.start_seq,r15
	jump	ne,(r15)
	nop

	; Stop command
	movei	#CUR_PLAYING,r8
	moveq	#0,r9
	store	r9,(r8)
	movei	#CUR_NIBBLES,r8
	store	r9,(r8)
	movei	#MAIL_SFX_STATUS,r8
	store	r9,(r8)			; safe: preceded by external load MAIL_SFX_SEQ
	movei	#main_loop,r15
	jump	(r15)
	nop

.start_seq:
	movei	#SEQ_START,r8
	store	r7,(r8)
	movei	#SEQ_PTR,r8
	store	r7,(r8)
	movei	#CUR_NIBBLES,r8
	moveq	#0,r9
	store	r9,(r8)
	movei	#REPEAT_CNT,r8
	store	r9,(r8)
	movei	#CUR_PLAYING,r8
	moveq	#1,r9
	store	r9,(r8)
	movei	#MAIL_SFX_STATUS,r8
	store	r9,(r8)			; status = 1 (playing)

chk_seq:
	movei	#CUR_PLAYING,r0
	load	(r0),r1
	cmpq	#0,r1
	movei	#main_loop,r15
	jump	eq,(r15)
	nop

	movei	#CUR_NIBBLES,r0
	load	(r0),r1
	cmpq	#0,r1
	jump	ne,(r15)
	nop

seq_next:
	; Read 16-bit big-endian word at SEQ_PTR in DRAM
	movei	#SEQ_PTR,r10
	load	(r10),r11		; r11 = seq_ptr
	move	r11,r12
	moveq	#3,r13
	not	r13
	and	r13,r12			; r12 = seq_ptr & ~3
	load	(r12),r14
	or	r14,r14
	btst	#1,r11
	jr	ne,.seq_low_word
	nop
	shrq	#16,r14
.seq_low_word:
	shlq	#16,r14
	sharq	#16,r14			; r14 = signed 16-bit cmd

	; cmd == 0 -> stop
	cmpq	#0,r14
	movei	#.seq_not_zero,r15
	jump	ne,(r15)
	nop
	movei	#CUR_PLAYING,r8
	moveq	#0,r9
	store	r9,(r8)
	movei	#MAIL_SFX_GEN,r2
	load	(r2),r3			; external load before external store [HWBugs]
	or	r3,r3
	movei	#MAIL_SFX_STATUS,r8
	store	r9,(r8)
	movei	#main_loop,r15
	jump	(r15)
	nop

.seq_not_zero:
	; cmd == -1 -> loop to SEQ_START
	moveq	#1,r0
	neg	r0
	cmp	r0,r14
	jr	ne,.seq_not_loop
	nop
	movei	#SEQ_START,r0
	load	(r0),r1
	store	r1,(r10)
	movei	#seq_next,r15
	jump	(r15)
	nop

.seq_not_loop:
	; Advance SEQ_PTR += 2 unless REPEAT_CNT < 0
	movei	#REPEAT_CNT,r1
	load	(r1),r0
	cmpq	#0,r0
	jr	pl,.seq_adv
	nop
	addq	#1,r0
	store	r0,(r1)
	jr	.seq_ptr_ok
	nop
.seq_adv:
	addq	#2,r11
	store	r11,(r10)
.seq_ptr_ok:

	; cmd < -1 -> store negative repeat count in REPEAT_CNT and fetch next word
	cmpq	#0,r14
	jr	pl,.seq_not_neg
	nop
	movei	#REPEAT_CNT,r1
	store	r14,(r1)
	movei	#seq_next,r15
	jump	(r15)
	nop
.seq_not_neg:
	movei	#seq_next,r15

	; cmd >= 200 -> OVERRIDE_DATA = cmd - 200
	movei	#200,r0
	cmp	r0,r14
	jr	mi,.seq_chk_130
	nop
	sub	r0,r14
	movei	#OVERRIDE_DATA,r1
	store	r14,(r1)
	jump	(r15)
	nop

.seq_chk_130:
	movei	#130,r0
	cmp	r0,r14
	jump	pl,(r15)
	nop

	; 101..129 -> override mode (idx = cmd - 101, ctrl = 1, data = OVERRIDE_DATA)
	movei	#100,r0
	cmp	r0,r14
	jr	mi,.seq_normal
	nop
	subq	#1,r14
	sub	r0,r14			; idx = cmd - 101
	moveq	#1,r20			; flag: use override
	jr	.load_sample
	nop

.seq_normal:
	subq	#1,r14			; idx = cmd - 1
	moveq	#0,r20			; flag: use sample header

.load_sample:
	; hdr = *(uint32*)(MAIL_SFX_TAB + idx*4) + MAIL_SFX_BASE
	movei	#MAIL_SFX_TAB,r0
	load	(r0),r1
	shlq	#2,r14
	add	r14,r1
	load	(r1),r2			; sample offset
	movei	#MAIL_SFX_BASE,r0
	load	(r0),r3
	or	r3,r3
	add	r3,r2			; r2 = hdr (aligned long in RAM)

	; Read hdr[0..3] -> r4 and hdr[4..7] (nibble_count) -> r5 (supports 2-byte alignment)
	btst	#1,r2
	jr	ne,.hdr_unaligned
	nop
	load	(r2),r4
	addq	#4,r2
	load	(r2),r5
	addq	#4,r2			; r2 = hdr + 8
	movei	#.hdr_ready,r15
	jump	(r15)
	nop
.hdr_unaligned:
	move	r2,r1
	subq	#2,r1			; 4-byte aligned addr = hdr - 2
	load	(r1),r4			; [prev_lo16 | hdr[0..1]]
	addq	#4,r1
	load	(r1),r6			; [hdr[2..3] | hdr[4..5]]
	addq	#4,r1
	load	(r1),r5			; [hdr[6..7] | next_hi16]
	or	r5,r5			; wait for load pipeline
	move	r6,r1
	shlq	#16,r4			; hdr[0..1] << 16
	shrq	#16,r1			; hdr[2..3]
	or	r1,r4			; r4 = hdr[0..3]
	shlq	#16,r6			; hdr[4..5] << 16
	shrq	#16,r5			; hdr[6..7]
	or	r6,r5			; r5 = hdr[4..7] (nibble_count)
	addq	#8,r2			; r2 = hdr + 8
.hdr_ready:
	or	r4,r4

	cmpq	#0,r20
	jr	eq,.use_hdr_rate
	nop
	movei	#OVERRIDE_DATA,r6
	load	(r6),r7			; r7 = data
	moveq	#1,r8			; r8 = ctrl = 1
	jr	.calc_step
	nop

.use_hdr_rate:
	move	r4,r7
	shrq	#16,r7
	movei	#$FF,r9
	and	r9,r7			; r7 = hdr[1] (data)
	move	r4,r8
	and	r9,r8			; r8 = hdr[3] (ctrl)

.calc_step:
	cmpq	#0,r7
	jr	ne,.data_nz
	nop
	movei	#256,r7
.data_nz:
	; Clamp ctrl to 1..7 -> index 0..6
	subq	#1,r8
	cmpq	#0,r8
	jr	pl,.ctrl_lo_ok
	nop
	moveq	#0,r8
.ctrl_lo_ok:
	cmpq	#7,r8
	jr	mi,.ctrl_hi_ok
	nop
	moveq	#6,r8
.ctrl_hi_ok:
	movei	#prescale_tab,r9
	shlq	#2,r8
	add	r8,r9
	load	(r9),r10		; r10 = 2457600 / prescaler

	; rate_hz = r10 / data (r7)
	div	r7,r10
	or	r10,r10			; [HWBugs] sync div result before reusing/dividing!

	; step_q16 = (rate_hz << 16) / 20774
	shlq	#16,r10
	movei	#20774,r11
	div	r11,r10
	or	r10,r10			; [HWBugs] sync div result before store!

	; Set active sample state (set CUR_PTR/CUR_STEP before CUR_NIBBLES)
	movei	#CUR_STEP,r0
	store	r10,(r0)
	movei	#CUR_PHASE,r0
	moveq	#0,r1
	store	r1,(r0)

	; 0. Poll YM2149 shadow registers if MAIL_YM_ACTIVE != 0
	movei	#MAIL_YM_ACTIVE,r2
	load	(r2),r3
	movei	#YM_ACTIVE,r4
	store	r3,(r4)
	cmpq	#0,r3
	movei	#.ym_skip_poll,r15
	jump	eq,(r15)
	nop

	movei	#MAIL_YM_REGS,r2
	load	(r2),r4			; r4 = [reg0 | reg1 | reg2 | reg3]
	addq	#4,r2
	load	(r2),r5			; r5 = [reg4 | reg5 | reg6 | reg7]
	addq	#4,r2
	load	(r2),r6			; r6 = [reg8 | reg9 | reg10 | reg11]
	or	r6,r6

	; Channel A period: ((reg1 & $0F) << 8) | reg0, clamp >= 12, << 8
	move	r4,r7
	shrq	#24,r7			; reg0
	move	r4,r8
	shrq	#16,r8
	moveq	#$0F,r9
	and	r9,r8			; reg1 & $0F
	shlq	#8,r8
	or	r8,r7
	moveq	#12,r10
	cmp	r10,r7
	jr	pl,.ym_pa_ok
	nop
	move	r10,r7
.ym_pa_ok:
	shlq	#8,r7
	movei	#YM_PER_A,r11
	store	r7,(r11)

	; Channel B period: ((reg3 & $0F) << 8) | reg2, clamp >= 12, << 8
	move	r4,r7
	shrq	#8,r7
	movei	#$FF,r12
	and	r12,r7			; reg2
	move	r4,r8
	and	r9,r8			; reg3 & $0F
	shlq	#8,r8
	or	r8,r7
	cmp	r10,r7
	jr	pl,.ym_pb_ok
	nop
	move	r10,r7
.ym_pb_ok:
	shlq	#8,r7
	movei	#YM_PER_B,r11
	store	r7,(r11)

	; Channel C period: ((reg5 & $0F) << 8) | reg4, clamp >= 12, << 8
	move	r5,r7
	shrq	#24,r7			; reg4
	move	r5,r8
	shrq	#16,r8
	and	r9,r8			; reg5 & $0F
	shlq	#8,r8
	or	r8,r7
	cmp	r10,r7
	jr	pl,.ym_pc_ok
	nop
	move	r10,r7
.ym_pc_ok:
	shlq	#8,r7
	movei	#YM_PER_C,r11
	store	r7,(r11)

	; Noise period: reg6 & $1F, clamp >= 1, << 8
	move	r5,r7
	shrq	#8,r7
	moveq	#$1F,r10
	and	r10,r7
	cmpq	#1,r7
	jr	pl,.ym_pn_ok
	nop
	moveq	#1,r7
.ym_pn_ok:
	shlq	#8,r7
	movei	#YM_PER_N,r11
	store	r7,(r11)

	; Mixer: reg7 & $3F
	movei	#$3F,r10
	and	r10,r5
	movei	#YM_MIX,r11
	store	r5,(r11)

	; Volumes A, B, C: reg8..10 & $0F
	move	r6,r7
	shrq	#24,r7
	and	r9,r7
	movei	#YM_VOL_A,r11
	store	r7,(r11)
	move	r6,r7
	shrq	#16,r7
	and	r9,r7
	movei	#YM_VOL_B,r11
	store	r7,(r11)
	move	r6,r7
	shrq	#8,r7
	and	r9,r7
	movei	#YM_VOL_C,r11
	store	r7,(r11)
.ym_skip_poll:
	movei	#CUR_NIB_HALF,r0
	store	r1,(r0)
	movei	#CUR_PTR,r0
	store	r2,(r0)
	movei	#CUR_NIBBLES,r0
	store	r5,(r0)

	movei	#main_loop,r15
	jump	(r15)
	nop

; ---------------------------------------------------------------------------
; i2s_isr (Bank 0, 20,774 Hz)
; ---------------------------------------------------------------------------
i2s_isr:
	movei	#CUR_PLAYING,r0
	load	(r0),r1
	cmpq	#0,r1
	movei	#isr_silence,r15
	jump	eq,(r15)
	nop

	movei	#CUR_NIBBLES,r2
	load	(r2),r3
	cmpq	#1,r3
	jump	mi,(r15)
	nop

	; Advance phase accumulator
	movei	#CUR_PHASE,r4
	load	(r4),r5
	movei	#CUR_STEP,r6
	load	(r6),r7
	add	r7,r5

	movei	#$00010000,r8
	cmp	r8,r5
	movei	#isr_smooth,r15
	jump	mi,(r15)
	nop

isr_advance:
	sub	r8,r5
	; Fetch next 4-bit nibble from CUR_PTR (low nibble first, then high nibble)
	movei	#CUR_PTR,r9
	load	(r9),r10		; byte ptr
	move	r10,r11
	moveq	#3,r12
	not	r12
	and	r12,r11			; aligned long addr
	load	(r11),r13		; 32-bit DRAM load
	or	r13,r13
	moveq	#3,r12
	and	r10,r12			; byte lane 0..3
	moveq	#3,r14
	sub	r12,r14			; shift bytes = 3 - lane
	shlq	#3,r14			; shift bits = (3 - lane) * 8
	sh	r14,r13			; positive shift = RIGHT -> byte in bits 7..0

	movei	#CUR_NIB_HALF,r16
	load	(r16),r17
	cmpq	#0,r17
	jr	ne,.hi_nib
	nop
	moveq	#1,r17
	store	r17,(r16)
	jr	.nib_ready
	nop
.hi_nib:
	moveq	#0,r17
	store	r17,(r16)
	shrq	#4,r13
	addq	#1,r10
	store	r10,(r9)
.nib_ready:
	moveq	#$0F,r12
	and	r12,r13			; nibble 0..15

	; Lookup signed 16-bit sample in YM_DAC_LUT
	movei	#YM_DAC_LUT,r18
	shlq	#2,r13
	add	r13,r18
	load	(r18),r19
	movei	#CUR_OUT,r20
	store	r19,(r20)

	subq	#1,r3
	cmpq	#1,r3
	jr	mi,.nibs_done
	nop
	cmp	r8,r5
	movei	#isr_advance,r15
	jump	pl,(r15)
	nop
.nibs_done:
	store	r3,(r2)			; update CUR_NIBBLES

isr_smooth:
	store	r5,(r4)			; update CUR_PHASE
	movei	#CUR_OUT,r0
	load	(r0),r1			; target
	movei	#SMOOTH_Y,r2
	load	(r2),r3			; y
	sub	r3,r1
	sharq	#2,r1			; (target - y) >> 2
	add	r1,r3
	store	r3,(r2)
	movei	#isr_output,r15
	jump	(r15)
	nop

isr_silence:
	; Smooth decay toward 0
	movei	#SMOOTH_Y,r2
	load	(r2),r3
	move	r3,r1
	sharq	#3,r1
	sub	r1,r3
	cmpq	#8,r3
	jr	pl,.sil_store
	nop
	moveq	#8,r0
	neg	r0
	cmp	r0,r3
	jr	mi,.sil_store
	nop
	moveq	#0,r3
.sil_store:
	store	r3,(r2)

isr_output:
	; Mix YM2149 PSG synth if YM_ACTIVE != 0
	movei	#YM_ACTIVE,r0
	load	(r0),r1
	cmpq	#0,r1
	movei	#.ym_synth_done,r15
	jump	eq,(r15)
	nop

	movei	#3081,r10		; tone step Q8 (250000 / 20774 << 8)
	; Channel A tone
	movei	#YM_CNT_A,r0
	load	(r0),r1
	sub	r10,r1
	cmpq	#0,r1
	movei	#.ym_ta_ok,r15
	jump	pl,(r15)
	nop
	movei	#YM_PER_A,r2
	load	(r2),r4
	add	r4,r1
	cmpq	#0,r1
	jr	pl,.ym_ta_pos
	nop
	moveq	#0,r1
.ym_ta_pos:
	movei	#YM_OUT_A,r2
	load	(r2),r4
	moveq	#1,r5
	xor	r5,r4
	store	r4,(r2)
.ym_ta_ok:
	store	r1,(r0)

	; Channel B tone
	movei	#YM_CNT_B,r0
	load	(r0),r1
	sub	r10,r1
	cmpq	#0,r1
	movei	#.ym_tb_ok,r15
	jump	pl,(r15)
	nop
	movei	#YM_PER_B,r2
	load	(r2),r4
	add	r4,r1
	cmpq	#0,r1
	jr	pl,.ym_tb_pos
	nop
	moveq	#0,r1
.ym_tb_pos:
	movei	#YM_OUT_B,r2
	load	(r2),r4
	moveq	#1,r5
	xor	r5,r4
	store	r4,(r2)
.ym_tb_ok:
	store	r1,(r0)

	; Channel C tone
	movei	#YM_CNT_C,r0
	load	(r0),r1
	sub	r10,r1
	cmpq	#0,r1
	movei	#.ym_tc_ok,r15
	jump	pl,(r15)
	nop
	movei	#YM_PER_C,r2
	load	(r2),r4
	add	r4,r1
	cmpq	#0,r1
	jr	pl,.ym_tc_pos
	nop
	moveq	#0,r1
.ym_tc_pos:
	movei	#YM_OUT_C,r2
	load	(r2),r4
	moveq	#1,r5
	xor	r5,r4
	store	r4,(r2)
.ym_tc_ok:
	store	r1,(r0)

	; Noise LFSR (step Q8 = 1540)
	movei	#1540,r10
	movei	#YM_CNT_N,r0
	load	(r0),r1
	sub	r10,r1
	cmpq	#0,r1
	movei	#.ym_tn_ok,r15
	jump	pl,(r15)
	nop
	movei	#YM_PER_N,r2
	load	(r2),r4
	add	r4,r1
	cmpq	#0,r1
	jr	pl,.ym_tn_pos
	nop
	moveq	#0,r1
.ym_tn_pos:
	movei	#YM_LFSR,r2
	load	(r2),r4
	move	r4,r5
	shrq	#3,r5
	xor	r4,r5
	moveq	#1,r6
	and	r6,r5
	shrq	#1,r4
	shlq	#16,r5
	or	r5,r4
	store	r4,(r2)
.ym_tn_ok:
	store	r1,(r0)

	; Mix A, B, C -> add to r3
	movei	#YM_MIX,r0
	load	(r0),r10		; r10 = mix
	movei	#YM_LFSR,r0
	load	(r0),r11
	moveq	#1,r12
	and	r12,r11			; r11 = noise bit (0 or 1)
	movei	#YM_PSG_VOL,r13

	; Ch A
	movei	#YM_OUT_A,r0
	load	(r0),r4
	move	r10,r5
	and	r12,r5			; mix bit 0
	or	r5,r4
	move	r10,r5
	shrq	#3,r5
	and	r12,r5			; mix bit 3
	or	r11,r5
	and	r5,r4
	cmpq	#0,r4
	jr	eq,.ym_mix_b
	nop
	movei	#YM_VOL_A,r0
	load	(r0),r6
	shlq	#2,r6
	add	r13,r6
	load	(r6),r7
	add	r7,r3
.ym_mix_b:
	movei	#YM_OUT_B,r0
	load	(r0),r4
	move	r10,r5
	shrq	#1,r5
	and	r12,r5			; mix bit 1
	or	r5,r4
	move	r10,r5
	shrq	#4,r5
	and	r12,r5			; mix bit 4
	or	r11,r5
	and	r5,r4
	cmpq	#0,r4
	jr	eq,.ym_mix_c
	nop
	movei	#YM_VOL_B,r0
	load	(r0),r6
	shlq	#2,r6
	add	r13,r6
	load	(r6),r7
	add	r7,r3
.ym_mix_c:
	movei	#YM_OUT_C,r0
	load	(r0),r4
	move	r10,r5
	shrq	#2,r5
	and	r12,r5			; mix bit 2
	or	r5,r4
	move	r10,r5
	shrq	#5,r5
	and	r12,r5			; mix bit 5
	or	r11,r5
	and	r5,r4
	cmpq	#0,r4
	jr	eq,.ym_synth_done
	nop
	movei	#YM_VOL_C,r0
	load	(r0),r6
	shlq	#2,r6
	add	r13,r6
	load	(r6),r7
	add	r7,r3
.ym_synth_done:

	; 1-pole DC blocker (Q8 fixed-point, alpha = 1/128 -> ~26 Hz HPF)
	movei	#DC_AVG,r4
	load	(r4),r5			; r5 = dc_q8
	move	r3,r6
	shlq	#8,r6			; r6 = sample << 8
	sub	r5,r6			; r6 = (sample << 8) - dc_q8
	sharq	#7,r6			; r6 = delta_q8
	cmpq	#0,r6
	jr	ne,.dc_upd
	nop
	cmpq	#0,r3
	jr	ne,.dc_upd
	nop
	moveq	#0,r5			; snap tiny residual DC to exact 0 on silence
.dc_upd:
	add	r6,r5
	store	r5,(r4)
	sharq	#8,r5			; dc_int
	sub	r5,r3			; r3 = sample - dc_int

	movei	#LTXD,r0
	store	r3,(r0)
	movei	#RTXD,r0
	store	r3,(r0)

	; Wake main loop every 32 samples (~1.5 ms) or when CUR_NIBBLES == 0
	movei	#ISR_TICK,r0
	load	(r0),r1
	addq	#1,r1
	moveq	#31,r2
	and	r2,r1
	store	r1,(r0)
	cmpq	#0,r1
	jr	eq,.do_wake
	nop
	movei	#CUR_NIBBLES,r4
	load	(r4),r5
	cmpq	#0,r5
	jr	ne,.skip_wake
	nop
.do_wake:
	movei	#DSP_WAKE_FLAG,r6
	moveq	#1,r7
	store	r7,(r6)
.skip_wake:
	; Clear IMASK (bit 3) and I2S latch (bit 10) and return from interrupt
	movei	#D_FLAGS,r30
	load	(r30),r29
	bclr	#3,r29
	bset	#10,r29
	load	(r31),r28
	addq	#2,r28
	addq	#4,r31
	jump	(r28)
	store	r29,(r30)

; ---------------------------------------------------------------------------
; Constant Tables in DSP SRAM (32-bit aligned, read via 32-bit load ONLY)
; ---------------------------------------------------------------------------
	.long
prescale_tab:
	dc.l	614400			; ctrl 1: /4
	dc.l	245760			; ctrl 2: /10
	dc.l	153600			; ctrl 3: /16
	dc.l	49152			; ctrl 4: /50
	dc.l	38400			; ctrl 5: /64
	dc.l	24576			; ctrl 6: /100
	dc.l	12288			; ctrl 7: /200

YM_DAC_LUT:
	dc.l	-6600
	dc.l	-6200
	dc.l	-5700
	dc.l	-5100
	dc.l	-4300
	dc.l	-3300
	dc.l	-2100
	dc.l	-600
	dc.l	1100
	dc.l	3000
	dc.l	5000
	dc.l	7100
	dc.l	9200
	dc.l	11200
	dc.l	13000
	dc.l	14600

YM_PSG_VOL:
	dc.l	0
	dc.l	35
	dc.l	50
	dc.l	70
	dc.l	100
	dc.l	140
	dc.l	200
	dc.l	280
	dc.l	400
	dc.l	565
	dc.l	800
	dc.l	1130
	dc.l	1600
	dc.l	2260
	dc.l	3200
	dc.l	4500
