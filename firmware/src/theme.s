@ theme.s - dual-theme selector (Boykisser / Default) in System Settings, zero-copy runtime UI
@ override loader ("3:/System file/<N+300>.jpg" with negative-lookup RAM bitmap THEME_MISS),
@ boot splash / 4bpp logo switcher, and embedded BOYNIRSi 4bpp bitmap.
@ Added in boyfnirsi (2026-12-30), licensed under the FNIRSI 2C53T Firmware Rewrite Non-Commercial License.
	.syntax unified
	.arch armv7e-m
	.fpu fpv4-sp-d16
	.thumb

	.include "src/parts/reserved_ram.inc"

	.section .text.theme,"ax",%progbits
	.p2align 2

@ ----------------------------------------------------------------------------
@ theme_miss_clear - clears the 256-bit (32-byte) THEME_MISS negative cache so all 301..499.jpg
@ overrides are re-probed on demand. Preserves all registers.
@ ----------------------------------------------------------------------------
	.global	theme_miss_clear
	.thumb_func
	.type	theme_miss_clear, %function
theme_miss_clear:
	push	{r0, r1, r2}
	movw	r0, #(THEME_MISS & 0xffff)
	movt	r0, #(THEME_MISS >> 16)
	movs	r1, #0
	movs	r2, #8
1:	str	r1, [r0], #4
	subs	r2, #1
	bne	1b
	pop	{r0, r1, r2}
	bx	lr
	.size	theme_miss_clear, . - theme_miss_clear

@ ----------------------------------------------------------------------------
@ theme_fs_startup - called in system_bring_up in place of `bl filesystem_startup_setup` (before the
@ off-state charging loop and boot splash). Loads V2_THEME from flash record 0x08006130, clears
@ THEME_MISS, and tail-calls filesystem_startup_setup.
@ ----------------------------------------------------------------------------
	.global	theme_fs_startup
	.thumb_func
	.type	theme_fs_startup, %function
theme_fs_startup:
	push	{r4, lr}
	movw	r0, #((SETTINGS_PAGE + REC_OFF) & 0xffff)
	movt	r0, #((SETTINGS_PAGE + REC_OFF) >> 16)
	bl	record_read_theme
	movw	r1, #(V2 & 0xffff)
	movt	r1, #(V2 >> 16)
	strb	r0, [r1, #V2_THEME]
	bl	theme_miss_clear
	pop	{r4, lr}
	b.w	filesystem_startup_setup
	.size	theme_fs_startup, . - theme_fs_startup

@ ----------------------------------------------------------------------------
@ theme_boot_logo_open - called at the tail of boot_hook_then_file_open for "2:/LOGO/LOGO2C53T.jpg".
@ When V2_THEME != 0 (Default), skips the custom Boykisser JPEG splash by returning FR_NO_FILE (4) so
@ system_bring_up runs the classic falling-dot 4bpp logo animation.
@ ----------------------------------------------------------------------------
	.global	theme_boot_logo_open
	.thumb_func
	.type	theme_boot_logo_open, %function
theme_boot_logo_open:
	movw	r3, #((V2 + V2_THEME) & 0xffff)
	movt	r3, #((V2 + V2_THEME) >> 16)
	ldrb	r3, [r3]
	cbz	r3, 1f
	movs	r0, #4
	bx	lr
1:	b.w	file_open
	.size	theme_boot_logo_open, . - theme_boot_logo_open

@ ----------------------------------------------------------------------------
@ theme_get_logo_r0 - returns r0 = logo_boynirsi when V2_THEME == 0 (Boykisser), else d_0804ca24
@ (Default). Modifies only r0 and flags; keeps r1-r12.
@ ----------------------------------------------------------------------------
	.global	theme_get_logo_r0
	.thumb_func
	.type	theme_get_logo_r0, %function
theme_get_logo_r0:
	movw	r0, #((V2 + V2_THEME) & 0xffff)
	movt	r0, #((V2 + V2_THEME) >> 16)
	ldrb	r0, [r0]
	cbnz	r0, 1f
	ldr	r0, =logo_boynirsi
	bx	lr
1:	ldr	r0, =d_0804ca24
	bx	lr
	.size	theme_get_logo_r0, . - theme_get_logo_r0

@ ----------------------------------------------------------------------------
@ theme_file_open - drop-in replacement for `bl file_open` in decode_image_file_with_offset.
@ r0 = file_obj, r1 = path, r2 = mode (1 = read).
@ In Boykisser mode (V2_THEME == 0), redirects "3:/System file/<N>.jpg" (1 <= N <= 199) to
@ "3:/System file/<N+300>.jpg" if that override exists, caching misses in THEME_MISS (32 bytes) so
@ unmodified icons incur zero extra SPI flash reads after their first draw.
@ ----------------------------------------------------------------------------
	.global	theme_file_open
	.thumb_func
	.type	theme_file_open, %function
theme_file_open:
	movw	r3, #((V2 + V2_THEME) & 0xffff)
	movt	r3, #((V2 + V2_THEME) >> 16)
	ldrb	r3, [r3]
	cmp	r3, #0
	bne.w	.Ltheme_orig
	cmp	r2, #1
	bne.w	.Ltheme_orig
	push	{r4, r5, r6, r7, r8, lr}
	sub	sp, #24
	mov	r4, r0				@ file_obj
	mov	r5, r1				@ orig_path
	mov	r6, r2				@ mode = 1
	adr	r0, s_theme_prefix		@ "3:/System file/" (15 chars)
	mov	r1, r5
	mov	r2, sp
	movs	r3, #15
1:	ldrb	r7, [r0], #1
	ldrb	r12, [r1], #1
	cmp	r7, r12
	bne	.Ltheme_fallback
	strb	r7, [r2], #1
	subs	r3, #1
	bne	1b
	ldrb	r3, [r1]			@ parse N (1..199), no leading '0'
	cmp	r3, #'0'
	beq	.Ltheme_fallback
	movs	r7, #0				@ r7 = N
	movs	r0, #0				@ digit count
2:	ldrb	r3, [r1]
	subs	r3, #'0'
	cmp	r3, #9
	bhi	3f
	add	r7, r7, r7, lsl #2
	add	r7, r3, r7, lsl #1
	adds	r1, #1
	adds	r0, #1
	cmp	r0, #4
	blo	2b
	b	.Ltheme_fallback
3:	cmp	r0, #0
	beq	.Ltheme_fallback
	subs	r3, r7, #1
	cmp	r3, #199
	bhs	.Ltheme_fallback		@ only 1..199 map to 301..499
	adr	r0, s_theme_suffix		@ verify ".jpg\0"
4:	ldrb	r3, [r0], #1
	ldrb	r12, [r1], #1
	cmp	r3, r12
	bne	.Ltheme_fallback
	cmp	r3, #0
	bne	4b
	movw	r8, #(THEME_MISS & 0xffff)
	movt	r8, #(THEME_MISS >> 16)
	lsrs	r0, r7, #3
	and	r1, r7, #7
	movs	r3, #1
	lsls	r3, r1
	ldrb	r12, [r8, r0]
	tst	r12, r3
	bne	.Ltheme_fallback		@ cached miss -> open original N.jpg immediately
	cmp	r7, #100			@ format 300 + N (301..499) at [sp + 15..22]
	blo	5f
	movs	r0, #'4'
	sub	r1, r7, #100
	b	6f
5:	movs	r0, #'3'
	mov	r1, r7
6:	strb	r0, [r2], #1
	movs	r0, #10
	udiv	r3, r1, r0
	mls	r1, r3, r0, r1
	adds	r3, #'0'
	adds	r1, #'0'
	strb	r3, [r2], #1
	strb	r1, [r2], #1
	adr	r0, s_theme_suffix
7:	ldrb	r3, [r0], #1
	strb	r3, [r2], #1
	cmp	r3, #0
	bne	7b
	mov	r0, r4
	mov	r1, sp
	mov	r2, r6
	bl	file_open
	cbz	r0, .Ltheme_hit
	lsrs	r0, r7, #3			@ not found: record in THEME_MISS
	and	r1, r7, #7
	movs	r2, #1
	lsls	r2, r1
	ldrb	r3, [r8, r0]
	orrs	r3, r2
	strb	r3, [r8, r0]
.Ltheme_fallback:
	mov	r0, r4
	mov	r1, r5
	mov	r2, r6
	add	sp, #24
	pop	{r4, r5, r6, r7, r8, lr}
.Ltheme_orig:
	b.w	file_open
.Ltheme_hit:
	add	sp, #24
	pop	{r4, r5, r6, r7, r8, pc}

	.p2align 2
s_theme_prefix:
	.asciz	"3:/System file/"
	.p2align 2
s_theme_suffix:
	.asciz	".jpg"
	.p2align 2
	.size	theme_file_open, . - theme_file_open

@ ----------------------------------------------------------------------------
@ draw_theme_page - right panel of System Settings item 3 ("Theme"): two radio-button rows
@ (0 = "Boykisser", 1 = "Default") at top y = 0x3e and 0x62, matching Startup on Boot's layout.
@ Entered via b.w from draw_page_by_selector_nibble (ui_pages_77.s) with sp -= 0x2c and {r4-r11, lr}
@ pushed; returns directly on its behalf.
@ ----------------------------------------------------------------------------
	.global	draw_theme_page
	.thumb_func
	.type	draw_theme_page, %function
draw_theme_page:
	movw	r0, #((V2 + V2_THEME) & 0xffff)
	movt	r0, #((V2 + V2_THEME) >> 16)
	ldrb	r8, [r0]
	cmp	r8, #1
	it	hi
	movhi	r8, #0				@ r8 = active theme (0 Boykisser, 1 Default)
	movs	r6, #0				@ r6 = row 0..1
	movs	r7, #0x3e			@ r7 = row top y (0x3e, 0x62)
.Ltheme_row_loop:
	movw	r4, #0xf8
	movt	r4, #0x2000
	ldrb.w	r0, [r4, #0xf69]		@ edit (0x20001061)
	cbz	r0, .Ltheme_row_normal
	ldrb.w	r0, [r4, #0xf6b]		@ sel (0x20001063)
	cmp	r0, r6
	bne	.Ltheme_row_normal
	@ Highlighted row: draw 72.jpg bar at (0x79, top - 1) and radio 75.jpg / 78.jpg at y = top + 7
	mov	r9, #2				@ colour index 2 (0x055f)
	ldr	r0, =t_080bc499			@ "3:/System file/72.jpg"
	movs	r1, #0x79
	subs	r2, r7, #1
	bl	decode_image_file_with_offset
	adds	r2, r7, #7
	cmp	r8, r6
	bne	1f
	ldr	r0, =t_080bc54a			@ "3:/System file/75.jpg" (radio ON, highlighted)
	movs	r1, #0x8e
	b	2f
1:	ldr	r0, =t_080bc5fc			@ "3:/System file/78.jpg" (radio OFF, highlighted)
	movs	r1, #0x8d
2:	bl	decode_image_file_with_offset
	b	.Ltheme_row_label

.Ltheme_row_normal:
	@ Unselected row: fill x = 0x7a..0x12f, y = top..top+0x1f with 0x18c3 into clip buffer 0x20008350
	mov	r9, #1				@ colour index 1 (0xffff)
	movw	r4, #0x8350
	movt	r4, #0x2000
	ldrh	r0, [r4, #0]			@ x0
	ldrh	r1, [r4, #2]			@ y0
	ldrh	r2, [r4, #4]			@ w
	ldrh	r3, [r4, #6]			@ h
	ldr	r5, [r4, #8]			@ buf
	add	r10, r0, r2			@ x1 = x0 + w
	add	r11, r1, r3			@ y1 = y0 + h
	movw	r12, #0x18c3
	mov	r3, r7				@ y = top
	adds	r4, r7, #0x20			@ y_end = top + 32
3:	cmp	r3, r1
	blo	6f
	cmp	r3, r11
	bhs	6f
	subs	lr, r3, r1
	mul	lr, lr, r2
	sub	lr, lr, r0			@ lr = (y - y0) * w - x0
	str	r4, [sp, #0x10]
	movs	r4, #0x7a			@ x = 0x7a..0x12f
4:	cmp	r4, r0
	blo	5f
	cmp	r4, r10
	bhs	5f
	add	r14, lr, r4
	strh.w	r12, [r5, r14, lsl #1]
	sub	lr, r14, r4			@ restore lr = (y - y0) * w - x0
5:	adds	r4, #1
	cmp.w	r4, #0x130
	blo	4b
	ldr	r4, [sp, #0x10]
6:	adds	r3, #1
	cmp	r3, r4
	blo	3b
	adds	r2, r7, #9
	movs	r1, #0x8e
	cmp	r8, r6
	ite	eq
	ldreq	r0, =t_080bc4f2			@ "3:/System file/74.jpg" (radio ON, normal)
	ldrne	r0, =t_080bc5cf			@ "3:/System file/77.jpg" (radio OFF, normal)
	bl	decode_image_file_with_offset

.Ltheme_row_label:
	ldr	r2, =theme_texts
	ldr.w	r3, [r2, r6, lsl #2]
	ldr	r1, =d_0804c180
	ldrh.w	r0, [r1, r9, lsl #1]
	movw	r2, #0x1114
	movt	r2, #0x2000
	str	r3, [sp, #0]
	strd	r2, r0, [sp, #4]
	movs	r0, #1
	str	r0, [sp, #0xc]
	movs	r0, #0xa2
	subs	r1, r7, #1
	movs	r2, #0x82
	movs	r3, #0x22
	bl	draw_wrapped_text_in_box
	adds	r6, #1
	adds	r7, #0x24
	cmp	r6, #2
	blo.w	.Ltheme_row_loop
	add	sp, #0x2c
	pop.w	{r4, r5, r6, r7, r8, r9, r10, r11, pc}
	.ltorg
	.size	draw_theme_page, . - draw_theme_page

@ ----------------------------------------------------------------------------
@ logo_boynirsi - 194 x 35 4 bpp, 3395 bytes: "BOYNIRS" + dotless i (Boykisser theme boot & About logo)
@ ----------------------------------------------------------------------------
	.p2align 2
	.global	logo_boynirsi
logo_boynirsi:
	.incbin	"assets/pictures/logo_boynirsi.bin"
.Llogo_boynirsi_end:
	.if (.Llogo_boynirsi_end - logo_boynirsi) != 194 * 35 / 2
	.error "logo_boynirsi must be 3395 bytes (194 x 35 at 4 bpp)"
	.endif
	.p2align 2
