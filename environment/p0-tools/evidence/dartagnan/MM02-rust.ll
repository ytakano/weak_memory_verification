; ModuleID = 'litmus.35f1e4db14ce903b-cgu.0'
source_filename = "litmus.35f1e4db14ce903b-cgu.0"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-unknown-linux-gnu"

%"core::sync::atomic::AtomicUsize" = type { i64 }
%"alloc::boxed::Box<dyn core::ops::function::FnOnce() + core::marker::Send>" = type { %"core::ptr::unique::Unique<dyn core::ops::function::FnOnce() + core::marker::Send>", %"alloc::alloc::Global" }
%"core::ptr::unique::Unique<dyn core::ops::function::FnOnce() + core::marker::Send>" = type { %"core::ptr::non_null::NonNull<dyn core::ops::function::FnOnce() + core::marker::Send>", %"core::marker::PhantomData<dyn core::ops::function::FnOnce() + core::marker::Send>" }
%"core::ptr::non_null::NonNull<dyn core::ops::function::FnOnce() + core::marker::Send>" = type { { ptr, ptr } }
%"core::marker::PhantomData<dyn core::ops::function::FnOnce() + core::marker::Send>" = type {}
%"alloc::alloc::Global" = type {}
%"core::mem::maybe_uninit::MaybeUninit<std::thread::scoped::ScopedJoinHandle<'_, u32>>" = type { [4 x i64] }

@alloc_8d68fcbc011419193bd208f22e2789d1 = private unnamed_addr constant <{ [28 x i8] }> <{ [28 x i8] c"failed to write whole buffer" }>, align 1
@alloc_0c6bd0c1dc63d8d7fb1eb0c800f5dec2 = private unnamed_addr constant <{ ptr, [9 x i8], [7 x i8] }> <{ ptr @alloc_8d68fcbc011419193bd208f22e2789d1, [9 x i8] c"\1C\00\00\00\00\00\00\00\17", [7 x i8] undef }>, align 8
@alloc_1780b0530a2ec7c4a9af7eec1c50af2b = private unnamed_addr constant <{ [123 x i8] }> <{ [123 x i8] c"/home/ytakano/.rustup/toolchains/nightly-2024-12-02-x86_64-unknown-linux-gnu/lib/rustlib/src/rust/library/std/src/io/mod.rs" }>, align 1
@alloc_9cc5786e2699328d8714a1a538449eca = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_1780b0530a2ec7c4a9af7eec1c50af2b, [16 x i8] c"{\00\00\00\00\00\00\00\DD\06\00\00$\00\00\00" }>, align 8
@vtable.0 = private unnamed_addr constant <{ ptr, [16 x i8], ptr, ptr, ptr }> <{ ptr @"_ZN4core3ptr97drop_in_place$LT$std..io..Write..write_fmt..Adapter$LT$std..sys..pal..unix..stdio..Stderr$GT$$GT$17h100e227ea3a6796bE", [16 x i8] c"\10\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00", ptr @"_ZN80_$LT$std..io..Write..write_fmt..Adapter$LT$T$GT$$u20$as$u20$core..fmt..Write$GT$9write_str17h9df43a67ecf89986E", ptr @_ZN4core3fmt5Write10write_char17h94bac6ac7ad02c41E, ptr @_ZN4core3fmt5Write9write_fmt17h1981a090a864cdbcE }>, align 8
@alloc_a439077caaee6bab9af745f1531d72a4 = private unnamed_addr constant <{ [86 x i8] }> <{ [86 x i8] c"a formatting trait implementation returned an error when the underlying stream did not" }>, align 1
@alloc_ed2c704fe2f96e342c92d47db71cec22 = private unnamed_addr constant <{ ptr, [8 x i8] }> <{ ptr @alloc_a439077caaee6bab9af745f1531d72a4, [8 x i8] c"V\00\00\00\00\00\00\00" }>, align 8
@alloc_2b5eb31fedd14ced725c3e8b9ced5978 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_1780b0530a2ec7c4a9af7eec1c50af2b, [16 x i8] c"{\00\00\00\00\00\00\00h\07\00\00\15\00\00\00" }>, align 8
@vtable.1 = private unnamed_addr constant <{ [24 x i8], ptr, ptr, ptr }> <{ [24 x i8] c"\00\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00", ptr @"_ZN4core3ops8function6FnOnce40call_once$u7b$$u7b$vtable.shim$u7d$$u7d$17h5c672dfc69d96349E", ptr @"_ZN3std2rt10lang_start28_$u7b$$u7b$closure$u7d$$u7d$17ha8b8cae6bb6ded10E", ptr @"_ZN3std2rt10lang_start28_$u7b$$u7b$closure$u7d$$u7d$17ha8b8cae6bb6ded10E" }>, align 8
@alloc_216e124572f86a17dbd80056a5ff12b0 = private unnamed_addr constant <{ [127 x i8] }> <{ [127 x i8] c"/home/ytakano/.rustup/toolchains/nightly-2024-12-02-x86_64-unknown-linux-gnu/lib/rustlib/src/rust/library/std/src/thread/mod.rs" }>, align 1
@alloc_000348c7bf3f12b3da1e8bf0607bfe87 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_216e124572f86a17dbd80056a5ff12b0, [16 x i8] c"\7F\00\00\00\00\00\00\00\C0\06\00\00(\00\00\00" }>, align 8
@alloc_d7ef66017a32d22abe5fd86be4298d90 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_216e124572f86a17dbd80056a5ff12b0, [16 x i8] c"\7F\00\00\00\00\00\00\00\C0\06\00\00I\00\00\00" }>, align 8
@alloc_e3605bf48dd8479a638909176cc37fce = private unnamed_addr constant <{ [22 x i8] }> <{ [22 x i8] c"failed to spawn thread" }>, align 1
@alloc_1ceef52b4a5b7d9efd13951cc1b89270 = private unnamed_addr constant <{ [130 x i8] }> <{ [130 x i8] c"/home/ytakano/.rustup/toolchains/nightly-2024-12-02-x86_64-unknown-linux-gnu/lib/rustlib/src/rust/library/std/src/thread/scoped.rs" }>, align 1
@alloc_18e082cf62d71221ada67ee961331bd9 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_1ceef52b4a5b7d9efd13951cc1b89270, [16 x i8] c"\82\00\00\00\00\00\00\00\C8\00\00\00.\00\00\00" }>, align 8
@alloc_eb79d4397348808f123bc8cf6797ce2e = private unnamed_addr constant <{ [24 x i8] }> <{ [24 x i8] c"a scoped thread panicked" }>, align 1
@alloc_198df013c772c1ae8c70d4d658dd07e6 = private unnamed_addr constant <{ ptr, [8 x i8] }> <{ ptr @alloc_eb79d4397348808f123bc8cf6797ce2e, [8 x i8] c"\18\00\00\00\00\00\00\00" }>, align 8
@vtable.2 = private unnamed_addr constant <{ ptr, [16 x i8], ptr }> <{ ptr @"_ZN4core3ptr220drop_in_place$LT$std..thread..Builder..spawn_unchecked_$LT$litmus..parallel$LT$2_usize$GT$..$u7b$$u7b$closure$u7d$$u7d$..$u7b$$u7b$closure$u7d$$u7d$..$u7b$$u7b$closure$u7d$$u7d$$C$u32$GT$..$u7b$$u7b$closure$u7d$$u7d$$GT$17h66b8785cbb6e3610E", [16 x i8] c"H\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00", ptr @"_ZN4core3ops8function6FnOnce40call_once$u7b$$u7b$vtable.shim$u7d$$u7d$17h3f131a1a2aab212cE" }>, align 8
@alloc_2ab079c8e2d597e54114ea81b69c3724 = private unnamed_addr constant <{ [53 x i8] }> <{ [53 x i8] c"fatal runtime error: something here is badly broken!\0A" }>, align 1
@alloc_8f2b267b2da59f0ca40e685edf28fc06 = private unnamed_addr constant <{ ptr, [8 x i8] }> <{ ptr @alloc_2ab079c8e2d597e54114ea81b69c3724, [8 x i8] c"5\00\00\00\00\00\00\00" }>, align 8
@"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$3MIN17h87d33a8d78062a94E" = external local_unnamed_addr global %"core::sync::atomic::AtomicUsize"
@alloc_7a0078e56453c84a4274ce689b2bb39a = private unnamed_addr constant <{ [14 x i8] }> <{ [14 x i8] c"RUST_MIN_STACK" }>, align 1
@vtable.5 = private unnamed_addr constant <{ ptr, [16 x i8], ptr }> <{ ptr @"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E", [16 x i8] c"\08\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00", ptr @"_ZN58_$LT$std..io..error..Error$u20$as$u20$core..fmt..Debug$GT$3fmt17h4927fd0d5b57dfebE" }>, align 8
@vtable.6 = private unnamed_addr constant <{ ptr, [16 x i8], ptr }> <{ ptr @"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E", [16 x i8] c"\10\00\00\00\00\00\00\00\08\00\00\00\00\00\00\00", ptr @"_ZN67_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..fmt..Debug$GT$3fmt17h0b5b2cf5d3705644E" }>, align 8
@alloc_00ae4b301f7fab8ac9617c03fcbd7274 = private unnamed_addr constant <{ [43 x i8] }> <{ [43 x i8] c"called `Result::unwrap()` on an `Err` value" }>, align 1
@__rust_no_alloc_shim_is_unstable = external global i8
@alloc_cf8655ea352a29ef86bfa3effbde521b = private unnamed_addr constant <{ [91 x i8] }> <{ [91 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/rust/litmus.rs" }>, align 1
@alloc_46088c8da8e141bc413e151b584911e8 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_cf8655ea352a29ef86bfa3effbde521b, [16 x i8] c"[\00\00\00\00\00\00\00D\00\00\00\05\00\00\00" }>, align 8
@alloc_683fddd573f0b6281078b3fe8ef9f5d1 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_cf8655ea352a29ef86bfa3effbde521b, [16 x i8] c"[\00\00\00\00\00\00\00G\00\00\00)\00\00\00" }>, align 8
@alloc_5d19197d9f991e94a31405dde3cda51d = private unnamed_addr constant <{ [22 x i8] }> <{ [22 x i8] c"Public outcome reached" }>, align 1
@alloc_1a98a5308a7d84d00c14c27c59a051e7 = private unnamed_addr constant <{ ptr, [8 x i8] }> <{ ptr @alloc_5d19197d9f991e94a31405dde3cda51d, [8 x i8] c"\16\00\00\00\00\00\00\00" }>, align 8
@alloc_cac45b9fd8119ece2ebe67bbbd140f16 = private unnamed_addr constant <{ ptr, [16 x i8] }> <{ ptr @alloc_cf8655ea352a29ef86bfa3effbde521b, [16 x i8] c"[\00\00\00\00\00\00\00)\01\00\00\05\00\00\00" }>, align 8

; std::io::Write::write_fmt
; Function Attrs: nounwind nonlazybind
define internal fastcc noundef ptr @_ZN3std2io5Write9write_fmt17h4a887eacfb39e08dE(ptr noalias noundef nonnull align 1 %self, ptr noalias nocapture noundef readonly align 8 dereferenceable(48) %fmt) unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  %_10 = alloca [48 x i8], align 8
  %output = alloca [16 x i8], align 8
  call void @llvm.lifetime.start.p0(i64 16, ptr nonnull %output)
  store ptr %self, ptr %output, align 8
  %0 = getelementptr inbounds i8, ptr %output, i64 8
  store ptr null, ptr %0, align 8
; call core::fmt::write
  %1 = call noundef zeroext i1 @_ZN4core3fmt5write17h71df7391e8765678E(ptr noundef nonnull align 1 %output, ptr noalias noundef nonnull readonly align 8 dereferenceable(48) @vtable.0, ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(48) %fmt) #15
  br i1 %1, label %bb3, label %bb4

bb4:                                              ; preds = %start
  call void @llvm.experimental.noalias.scope.decl(metadata !4)
  %2 = load ptr, ptr %0, align 8, !alias.scope !4, !noundef !7
  %3 = icmp eq ptr %2, null
  br i1 %3, label %bb7, label %bb2.i

bb2.i:                                            ; preds = %bb4
  %4 = ptrtoint ptr %2 to i64
  %_5.i.i.i.i.i = and i64 %4, 3
  %switch.i.i.i.i = icmp eq i64 %_5.i.i.i.i.i, 1
  %spec.select.idx.i.i.i.i = sext i1 %switch.i.i.i.i to i64
  %spec.select.i.i.i.i = getelementptr i8, ptr %2, i64 %spec.select.idx.i.i.i.i
  br i1 %switch.i.i.i.i, label %bb2.i1.i.i.i.i, label %bb7

bb2.i1.i.i.i.i:                                   ; preds = %bb2.i
  call void @llvm.experimental.noalias.scope.decl(metadata !8)
  call void @llvm.experimental.noalias.scope.decl(metadata !11)
  %5 = getelementptr inbounds i8, ptr %spec.select.i.i.i.i, i64 8
  %_6.1.i.i.i.i.i.i.i.i = load ptr, ptr %5, align 8, !alias.scope !14, !noalias !15, !nonnull !7, !align !26, !noundef !7
  %6 = load ptr, ptr %_6.1.i.i.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !27
  %.not.i.i.i.i.i.i.i.i = icmp eq ptr %6, null
  br i1 %.not.i.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i.i.i:                      ; preds = %bb2.i1.i.i.i.i
  %_6.0.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !14, !noalias !15, !noundef !7
  call void %6(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i.i.i) #15, !noalias !27
  br label %bb2.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i:                              ; preds = %is_not_null.i.i.i.i.i.i.i.i, %bb2.i1.i.i.i.i
  call void @llvm.experimental.noalias.scope.decl(metadata !28)
  %ptr.0.i.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !31, !noalias !15, !nonnull !7, !noundef !7
  %7 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 8
  %8 = load i64, ptr %7, align 8, !range !32, !invariant.load !7, !noalias !33
  %9 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 16
  %10 = load i64, ptr %9, align 8, !range !34, !invariant.load !7, !noalias !33
  %11 = icmp ult i64 %10, -9223372036854775807
  call void @llvm.assume(i1 %11)
  %12 = icmp eq i64 %8, 0
  br i1 %12, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i", label %bb1.i.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i.i:                            ; preds = %bb2.i.i.i.i.i.i.i.i
  call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i.i.i, i64 noundef %8, i64 noundef %10) #15, !noalias !33
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i": ; preds = %bb1.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i
  call void @__rust_dealloc(ptr noundef %spec.select.i.i.i.i, i64 noundef 24, i64 noundef 8) #15, !noalias !35
  br label %bb7

bb3:                                              ; preds = %start
  %13 = load ptr, ptr %0, align 8, !noundef !7
  %14 = icmp eq ptr %13, null
  br i1 %14, label %bb9, label %bb7

bb7:                                              ; preds = %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i", %bb2.i, %bb4, %bb3
  %_0.sroa.0.0 = phi ptr [ %13, %bb3 ], [ null, %bb4 ], [ null, %bb2.i ], [ null, %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i" ]
  call void @llvm.lifetime.end.p0(i64 16, ptr nonnull %output)
  ret ptr %_0.sroa.0.0

bb9:                                              ; preds = %bb3
  call void @llvm.lifetime.start.p0(i64 48, ptr nonnull %_10)
  store ptr @alloc_ed2c704fe2f96e342c92d47db71cec22, ptr %_10, align 8
  %15 = getelementptr inbounds i8, ptr %_10, i64 8
  store i64 1, ptr %15, align 8
  %16 = getelementptr inbounds i8, ptr %_10, i64 32
  store ptr null, ptr %16, align 8
  %17 = getelementptr inbounds i8, ptr %_10, i64 16
  store ptr inttoptr (i64 8 to ptr), ptr %17, align 8
  %18 = getelementptr inbounds i8, ptr %_10, i64 24
  store i64 0, ptr %18, align 8
; call core::panicking::panic_fmt
  call void @_ZN4core9panicking9panic_fmt17h50cbc5603fabb2f5E(ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(48) %_10, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_2b5eb31fedd14ced725c3e8b9ced5978) #16
  unreachable
}

; std::rt::lang_start
; Function Attrs: nounwind nonlazybind
define hidden noundef i64 @_ZN3std2rt10lang_start17h5cf470606dd44ba3E(ptr noundef nonnull %main, i64 noundef %argc, ptr noundef %argv, i8 noundef %sigpipe) unnamed_addr #0 {
start:
  %_8 = alloca [8 x i8], align 8
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %_8)
  store ptr %main, ptr %_8, align 8
; call std::rt::lang_start_internal
  %0 = call noundef i64 @_ZN3std2rt19lang_start_internal17h167576b9b374adf9E(ptr noundef nonnull align 1 %_8, ptr noalias noundef nonnull readonly align 8 dereferenceable(48) @vtable.1, i64 noundef %argc, ptr noundef %argv, i8 noundef %sigpipe) #15
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %_8)
  ret i64 %0
}

; std::rt::lang_start::{{closure}}
; Function Attrs: inlinehint nounwind nonlazybind
define internal noundef i32 @"_ZN3std2rt10lang_start28_$u7b$$u7b$closure$u7d$$u7d$17ha8b8cae6bb6ded10E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(8) %_1) unnamed_addr #1 {
start:
  %_4 = load ptr, ptr %_1, align 8, !nonnull !7, !noundef !7
; call std::sys::backtrace::__rust_begin_short_backtrace
  tail call fastcc void @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17h3ffb714d06d37f3bE(ptr noundef nonnull %_4) #15
  ret i32 0
}

; std::sys::backtrace::__rust_begin_short_backtrace
; Function Attrs: noinline nounwind nonlazybind
define internal fastcc void @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17h3ffb714d06d37f3bE(ptr nocapture noundef nonnull readonly %f) unnamed_addr #2 {
start:
  tail call void %f() #15
  tail call void asm sideeffect "", "~{memory}"() #15, !srcloc !38
  ret void
}

; std::sys::backtrace::__rust_begin_short_backtrace
; Function Attrs: noinline nounwind nonlazybind
define internal fastcc noundef i32 @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17h77f5e7b71a5efd91E(ptr nocapture noundef nonnull readonly %f.0, ptr noundef nonnull align 4 %f.1) unnamed_addr #2 {
start:
  %_0.i = tail call noundef i32 %f.0(ptr noundef nonnull align 4 %f.1) #15
  tail call void asm sideeffect "", "~{memory}"() #15, !srcloc !38
  ret i32 %_0.i
}

; std::sys::backtrace::__rust_begin_short_backtrace
; Function Attrs: noinline nounwind nonlazybind
define internal fastcc void @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17ha10f692c60d6d868E(ptr noalias nocapture noundef readonly align 8 dereferenceable(32) %f) unnamed_addr #2 {
start:
  %_2.i = alloca [32 x i8], align 8
  call void @llvm.lifetime.start.p0(i64 32, ptr nonnull %_2.i), !noalias !39
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(32) %_2.i, ptr noundef nonnull readonly align 8 dereferenceable(32) %f, i64 32, i1 false)
; call std::thread::spawnhook::ChildSpawnHooks::run
  call void @_ZN3std6thread9spawnhook15ChildSpawnHooks3run17h5786e327830f7c4fE(ptr noalias nocapture noundef nonnull align 8 dereferenceable(32) %_2.i) #15, !noalias !39
  call void @llvm.lifetime.end.p0(i64 32, ptr nonnull %_2.i), !noalias !39
  tail call void asm sideeffect "", "~{memory}"() #15, !srcloc !38
  ret void
}

; core::fmt::Write::write_char
; Function Attrs: nounwind nonlazybind
define internal noundef zeroext i1 @_ZN4core3fmt5Write10write_char17h94bac6ac7ad02c41E(ptr noalias nocapture noundef align 8 dereferenceable(16) %self, i32 noundef range(i32 0, 1114112) %c) unnamed_addr #0 {
start:
  %_6 = alloca [4 x i8], align 4
  call void @llvm.lifetime.start.p0(i64 4, ptr nonnull %_6)
  store i32 0, ptr %_6, align 4
  %_51.i = icmp ult i32 %c, 128
  br i1 %_51.i, label %bb5.i, label %bb7.i

bb7.i:                                            ; preds = %start
  %_52.i = icmp ult i32 %c, 2048
  br i1 %_52.i, label %bb4.i, label %bb8.i

bb8.i:                                            ; preds = %bb7.i
  %_53.i = icmp ult i32 %c, 65536
  %0 = getelementptr inbounds i8, ptr %_6, i64 1
  br i1 %_53.i, label %bb3.i, label %bb2.i

bb2.i:                                            ; preds = %bb8.i
  %_37.i = lshr i32 %c, 18
  %1 = trunc nuw nsw i32 %_37.i to i8
  %2 = or disjoint i8 %1, -16
  store i8 %2, ptr %_6, align 4, !alias.scope !42
  %_40.i = lshr i32 %c, 12
  %3 = trunc i32 %_40.i to i8
  %_38.i = and i8 %3, 63
  %4 = or disjoint i8 %_38.i, -128
  store i8 %4, ptr %0, align 1, !alias.scope !42
  %_43.i = lshr i32 %c, 6
  %5 = trunc i32 %_43.i to i8
  %_41.i = and i8 %5, 63
  %6 = getelementptr inbounds i8, ptr %_6, i64 2
  %7 = or disjoint i8 %_41.i, -128
  store i8 %7, ptr %6, align 2, !alias.scope !42
  %8 = trunc i32 %c to i8
  %_44.i = and i8 %8, 63
  %9 = getelementptr inbounds i8, ptr %_6, i64 3
  %10 = or disjoint i8 %_44.i, -128
  store i8 %10, ptr %9, align 1, !alias.scope !42
  br label %_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E.exit

bb3.i:                                            ; preds = %bb8.i
  %_25.i = lshr i32 %c, 12
  %_23.i = trunc nuw nsw i32 %_25.i to i8
  %11 = or disjoint i8 %_23.i, -32
  store i8 %11, ptr %_6, align 4, !alias.scope !42
  %_28.i = lshr i32 %c, 6
  %12 = trunc i32 %_28.i to i8
  %_26.i = and i8 %12, 63
  %13 = or disjoint i8 %_26.i, -128
  store i8 %13, ptr %0, align 1, !alias.scope !42
  %14 = trunc i32 %c to i8
  %_29.i = and i8 %14, 63
  %15 = getelementptr inbounds i8, ptr %_6, i64 2
  %16 = or disjoint i8 %_29.i, -128
  store i8 %16, ptr %15, align 2, !alias.scope !42
  br label %_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E.exit

bb4.i:                                            ; preds = %bb7.i
  %_17.i = lshr i32 %c, 6
  %_15.i = trunc nuw nsw i32 %_17.i to i8
  %17 = or disjoint i8 %_15.i, -64
  store i8 %17, ptr %_6, align 4, !alias.scope !42
  %18 = trunc i32 %c to i8
  %_18.i = and i8 %18, 63
  %19 = getelementptr inbounds i8, ptr %_6, i64 1
  %20 = or disjoint i8 %_18.i, -128
  store i8 %20, ptr %19, align 1, !alias.scope !42
  br label %_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E.exit

bb5.i:                                            ; preds = %start
  %21 = trunc nuw nsw i32 %c to i8
  store i8 %21, ptr %_6, align 4, !alias.scope !42
  br label %_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E.exit

_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E.exit: ; preds = %bb2.i, %bb3.i, %bb4.i, %bb5.i
  %len.sroa.0.1.i = phi i64 [ 1, %bb5.i ], [ 2, %bb4.i ], [ 3, %bb3.i ], [ 4, %bb2.i ]
; call <std::io::Write::write_fmt::Adapter<T> as core::fmt::Write>::write_str
  %_0 = call noundef zeroext i1 @"_ZN80_$LT$std..io..Write..write_fmt..Adapter$LT$T$GT$$u20$as$u20$core..fmt..Write$GT$9write_str17h9df43a67ecf89986E"(ptr noalias noundef nonnull align 8 dereferenceable(16) %self, ptr noalias noundef nonnull readonly align 1 %_6, i64 noundef %len.sroa.0.1.i) #15
  call void @llvm.lifetime.end.p0(i64 4, ptr nonnull %_6)
  ret i1 %_0
}

; core::fmt::Write::write_fmt
; Function Attrs: nounwind nonlazybind
define internal noundef zeroext i1 @_ZN4core3fmt5Write9write_fmt17h1981a090a864cdbcE(ptr noalias noundef align 8 dereferenceable(16) %self, ptr noalias nocapture noundef readonly align 8 dereferenceable(48) %args) unnamed_addr #0 {
start:
; call core::fmt::write
  %0 = tail call noundef zeroext i1 @_ZN4core3fmt5write17h71df7391e8765678E(ptr noundef nonnull align 1 %self, ptr noalias noundef nonnull readonly align 8 dereferenceable(48) @vtable.0, ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(48) %args) #15
  ret i1 %0
}

; core::ops::function::FnOnce::call_once{{vtable.shim}}
; Function Attrs: inlinehint nounwind nonlazybind
define internal void @"_ZN4core3ops8function6FnOnce40call_once$u7b$$u7b$vtable.shim$u7d$$u7d$17h3f131a1a2aab212cE"(ptr noundef %_1) unnamed_addr #1 personality ptr @rust_eh_personality {
start:
  %_12.i = alloca [0 x i8], align 8
  %f.i.i = alloca [48 x i8], align 8
  %_x.i = alloca [8 x i8], align 8
  %_10.i = alloca [48 x i8], align 8
  %_8.i = alloca [8 x i8], align 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !45)
  call void @llvm.lifetime.start.p0(i64 0, ptr nonnull %_12.i)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !48)
  %_2.i.i = load i64, ptr %_1, align 8, !range !51, !alias.scope !52, !noundef !7
  %trunc.i.i = trunc nuw i64 %_2.i.i to i1
  %0 = getelementptr inbounds i8, ptr %_1, i64 8
  br i1 %trunc.i.i, label %bb2.i.i, label %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i"

bb2.i.i:                                          ; preds = %start
  %self4.i.i = load ptr, ptr %0, align 8, !alias.scope !52, !nonnull !7, !noundef !7
  %1 = atomicrmw add ptr %self4.i.i, i64 1 monotonic, align 8, !noalias !52
  %_11.i.i = icmp slt i64 %1, 0
  br i1 %_11.i.i, label %bb5.i.i, label %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i"

bb5.i.i:                                          ; preds = %bb2.i.i
  tail call void @llvm.trap()
  unreachable

"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i": ; preds = %start, %bb2.i.i
  %_0.sroa.0.0.i.i = phi i64 [ 1, %bb2.i.i ], [ 0, %start ]
  %_0.sroa.3.0.i.i = load ptr, ptr %0, align 8, !alias.scope !52, !nonnull !7, !noundef !7
; call std::thread::current::set_current
  %2 = tail call { i64, ptr } @_ZN3std6thread7current11set_current17h9525566106b8444bE(i64 noundef %_0.sroa.0.0.i.i, ptr noundef nonnull %_0.sroa.3.0.i.i) #15, !noalias !45
  %3 = extractvalue { i64, ptr } %2, 0
  %4 = icmp eq i64 %3, 2
  br i1 %4, label %bb5.i, label %bb2.i

bb2.i:                                            ; preds = %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i"
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %_8.i), !noalias !45
  call void @llvm.lifetime.start.p0(i64 48, ptr nonnull %_10.i), !noalias !45
  store ptr @alloc_8f2b267b2da59f0ca40e685edf28fc06, ptr %_10.i, align 8, !noalias !45
  %5 = getelementptr inbounds i8, ptr %_10.i, i64 8
  store i64 1, ptr %5, align 8, !noalias !45
  %6 = getelementptr inbounds i8, ptr %_10.i, i64 32
  store ptr null, ptr %6, align 8, !noalias !45
  %7 = getelementptr inbounds i8, ptr %_10.i, i64 16
  store ptr %_12.i, ptr %7, align 8, !noalias !45
  %8 = getelementptr inbounds i8, ptr %_10.i, i64 24
  store i64 0, ptr %8, align 8, !noalias !45
; call std::io::Write::write_fmt
  %9 = call fastcc noundef ptr @_ZN3std2io5Write9write_fmt17h4a887eacfb39e08dE(ptr noalias noundef nonnull align 1 %_12.i, ptr noalias nocapture noundef nonnull align 8 dereferenceable(48) %_10.i) #15, !noalias !45
  store ptr %9, ptr %_8.i, align 8, !noalias !45
  call void @llvm.lifetime.end.p0(i64 48, ptr nonnull %_10.i), !noalias !45
; call core::ptr::drop_in_place<core::result::Result<(),std::io::error::Error>>
  call fastcc void @"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %_8.i) #15, !noalias !45
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %_8.i), !noalias !45
; call std::sys::pal::unix::abort_internal
  call void @_ZN3std3sys3pal4unix14abort_internal17h7d7e9f64c74e1e05E() #16, !noalias !45
  unreachable

bb5.i:                                            ; preds = %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i"
; call std::thread::Thread::cname
  %10 = tail call { ptr, i64 } @_ZN3std6thread6Thread5cname17h5a0e7f4b16c4c0dcE(ptr noalias noundef nonnull readonly align 8 dereferenceable(16) %_1) #15
  %11 = extractvalue { ptr, i64 } %10, 0
  %12 = icmp eq ptr %11, null
  br i1 %12, label %bb9.i, label %bb8.i

bb8.i:                                            ; preds = %bb5.i
  %13 = extractvalue { ptr, i64 } %10, 1
; call std::sys::pal::unix::thread::Thread::set_name
  tail call void @_ZN3std3sys3pal4unix6thread6Thread8set_name17h34adfecd3ae8c219E(ptr noalias noundef nonnull readonly align 1 %11, i64 noundef %13) #15
  br label %bb9.i

bb9.i:                                            ; preds = %bb8.i, %bb5.i
  %14 = getelementptr inbounds i8, ptr %_1, i64 56
  %self.0.i = load ptr, ptr %14, align 8, !alias.scope !45, !nonnull !7, !noundef !7
  %15 = getelementptr inbounds i8, ptr %_1, i64 64
  %self.1.i = load ptr, ptr %15, align 8, !alias.scope !45, !nonnull !7, !noundef !7
  %16 = getelementptr inbounds i8, ptr %_1, i64 16
  %_23.sroa.0.sroa.0.0.copyload.i = load i32, ptr %16, align 8, !alias.scope !45
  %_23.sroa.0.sroa.4.0..sroa_idx.i = getelementptr inbounds i8, ptr %_1, i64 20
  %data.sroa.6.0.f.i.sroa_idx.i = getelementptr inbounds i8, ptr %f.i.i, i64 4
  call void @llvm.lifetime.start.p0(i64 48, ptr nonnull %f.i.i), !noalias !45
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 4 dereferenceable(28) %data.sroa.6.0.f.i.sroa_idx.i, ptr noundef nonnull align 4 dereferenceable(28) %_23.sroa.0.sroa.4.0..sroa_idx.i, i64 28, i1 false)
  store i32 %_23.sroa.0.sroa.0.0.copyload.i, ptr %f.i.i, align 8, !noalias !45
  %data.sroa.611.0.f.i.sroa_idx.i = getelementptr inbounds i8, ptr %f.i.i, i64 32
  store ptr %self.0.i, ptr %data.sroa.611.0.f.i.sroa_idx.i, align 8, !noalias !45
  %data.sroa.7.0.f.i.sroa_idx.i = getelementptr inbounds i8, ptr %f.i.i, i64 40
  store ptr %self.1.i, ptr %data.sroa.7.0.f.i.sroa_idx.i, align 8, !noalias !45
; call std::sys::backtrace::__rust_begin_short_backtrace
  call fastcc void @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17ha10f692c60d6d868E(ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(32) %f.i.i) #15
; call std::sys::backtrace::__rust_begin_short_backtrace
  %_0.i.i.i.i = tail call fastcc noundef i32 @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17h77f5e7b71a5efd91E(ptr noundef nonnull %self.0.i, ptr noundef nonnull align 4 %self.1.i) #15, !noalias !53
  call void @llvm.lifetime.end.p0(i64 48, ptr nonnull %f.i.i), !noalias !45
  %try_result.sroa.5.8.insert.ext.i = zext i32 %_0.i.i.i.i to i64
  %17 = inttoptr i64 %try_result.sroa.5.8.insert.ext.i to ptr
  %18 = getelementptr inbounds i8, ptr %_1, i64 48
  %self2.i = load ptr, ptr %18, align 8, !alias.scope !45, !nonnull !7, !noundef !7
  %_58.i = getelementptr inbounds i8, ptr %self2.i, i64 24
  tail call void @llvm.experimental.noalias.scope.decl(metadata !58)
  %_2.i5.i = load i64, ptr %_58.i, align 8, !range !51, !alias.scope !58, !noundef !7
  %19 = icmp eq i64 %_2.i5.i, 0
  br i1 %19, label %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i", label %bb2.i6.i

bb2.i6.i:                                         ; preds = %bb9.i
  %20 = getelementptr inbounds i8, ptr %self2.i, i64 32
  tail call void @llvm.experimental.noalias.scope.decl(metadata !61)
  %21 = load ptr, ptr %20, align 8, !alias.scope !64, !noundef !7
  %22 = icmp eq ptr %21, null
  br i1 %22, label %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i", label %bb2.i.i.i

bb2.i.i.i:                                        ; preds = %bb2.i6.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !65)
  %23 = getelementptr inbounds i8, ptr %self2.i, i64 40
  %_6.1.i.i.i.i = load ptr, ptr %23, align 8, !alias.scope !68, !nonnull !7, !align !26, !noundef !7
  %24 = load ptr, ptr %_6.1.i.i.i.i, align 8, !invariant.load !7, !noalias !68
  %.not.i.i.i.i = icmp eq ptr %24, null
  br i1 %.not.i.i.i.i, label %bb2.i.i.i7.i, label %is_not_null.i.i.i.i

is_not_null.i.i.i.i:                              ; preds = %bb2.i.i.i
  tail call void %24(ptr noundef nonnull align 1 %21) #15, !noalias !68
  br label %bb2.i.i.i7.i

bb2.i.i.i7.i:                                     ; preds = %is_not_null.i.i.i.i, %bb2.i.i.i
  %25 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i, i64 8
  %26 = load i64, ptr %25, align 8, !range !32, !invariant.load !7, !noalias !69
  %27 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i, i64 16
  %28 = load i64, ptr %27, align 8, !range !34, !invariant.load !7, !noalias !69
  %29 = icmp ult i64 %28, -9223372036854775807
  tail call void @llvm.assume(i1 %29)
  %30 = icmp eq i64 %26, 0
  br i1 %30, label %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i", label %bb1.i.i.i.i.i

bb1.i.i.i.i.i:                                    ; preds = %bb2.i.i.i7.i
  tail call void @__rust_dealloc(ptr noundef %21, i64 noundef %26, i64 noundef %28) #15, !noalias !69
  br label %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i"

"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i": ; preds = %bb1.i.i.i.i.i, %bb2.i.i.i7.i, %bb2.i6.i, %bb9.i
  store i64 1, ptr %_58.i, align 8
  %_24.sroa.4.0._58.sroa_idx.i = getelementptr inbounds i8, ptr %self2.i, i64 32
  store ptr null, ptr %_24.sroa.4.0._58.sroa_idx.i, align 8
  %_24.sroa.4.sroa.4.0._24.sroa.4.0._58.sroa_idx.sroa_idx.i = getelementptr inbounds i8, ptr %self2.i, i64 40
  store ptr %17, ptr %_24.sroa.4.sroa.4.0._24.sroa.4.0._58.sroa_idx.sroa_idx.i, align 8
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %_x.i), !noalias !45
  %31 = load ptr, ptr %18, align 8, !alias.scope !45, !nonnull !7, !noundef !7
  store ptr %31, ptr %_x.i, align 8, !noalias !45
  %32 = atomicrmw sub ptr %31, i64 1 release, align 8, !noalias !72
  %33 = icmp eq i64 %32, 1
  br i1 %33, label %bb2.i.i8.i, label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i"

bb2.i.i8.i:                                       ; preds = %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i"
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %_x.i) #15
  br label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i"

"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i": ; preds = %bb2.i.i8.i, %"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E.exit.i"
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %_x.i), !noalias !45
  tail call void @llvm.experimental.noalias.scope.decl(metadata !77)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !80)
  %_2.i.i.i = load i64, ptr %_1, align 8, !range !51, !alias.scope !83, !noundef !7
  %34 = icmp eq i64 %_2.i.i.i, 0
  br i1 %34, label %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E.exit", label %bb2.i.i9.i

bb2.i.i9.i:                                       ; preds = %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i"
  %35 = getelementptr inbounds i8, ptr %_1, i64 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !84)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !87)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !90)
  %self1.i.i.i.i.i.i = load ptr, ptr %35, align 8, !alias.scope !93, !nonnull !7, !noundef !7
  %36 = atomicrmw sub ptr %self1.i.i.i.i.i.i, i64 1 release, align 8, !noalias !94
  %37 = icmp eq i64 %36, 1
  br i1 %37, label %bb2.i.i.i.i.i.i, label %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E.exit"

bb2.i.i.i.i.i.i:                                  ; preds = %bb2.i.i9.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %35) #15
  br label %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E.exit"

"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E.exit": ; preds = %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i", %bb2.i.i9.i, %bb2.i.i.i.i.i.i
  call void @llvm.lifetime.end.p0(i64 0, ptr nonnull %_12.i)
  ret void
}

; core::ops::function::FnOnce::call_once{{vtable.shim}}
; Function Attrs: inlinehint nounwind nonlazybind
define internal noundef i32 @"_ZN4core3ops8function6FnOnce40call_once$u7b$$u7b$vtable.shim$u7d$$u7d$17h5c672dfc69d96349E"(ptr nocapture noundef readonly %_1) unnamed_addr #1 {
start:
  %0 = load ptr, ptr %_1, align 8, !nonnull !7, !noundef !7
; call std::sys::backtrace::__rust_begin_short_backtrace
  tail call fastcc void @_ZN3std3sys9backtrace28__rust_begin_short_backtrace17h3ffb714d06d37f3bE(ptr noundef nonnull readonly %0) #15, !noalias !95
  ret i32 0
}

; core::ops::function::FnOnce::call_once
; Function Attrs: inlinehint mustprogress nofree norecurse nounwind nonlazybind willreturn memory(argmem: readwrite)
define internal noundef i32 @_ZN4core3ops8function6FnOnce9call_once17h89094ef393f87988E(ptr nocapture noundef nonnull align 4 %0) unnamed_addr #3 {
start:
  %_4.i = getelementptr inbounds i8, ptr %0, i64 4
  store atomic i32 1, ptr %0 monotonic, align 4
  %1 = load atomic i32, ptr %_4.i monotonic, align 4
  ret i32 %1
}

; core::ops::function::FnOnce::call_once
; Function Attrs: inlinehint mustprogress nofree norecurse nounwind nonlazybind willreturn memory(argmem: readwrite)
define internal noundef i32 @_ZN4core3ops8function6FnOnce9call_once17ha1648856331a4a7aE(ptr nocapture noundef nonnull align 4 %0) unnamed_addr #3 {
start:
  %_3.i = getelementptr inbounds i8, ptr %0, i64 4
  store atomic i32 1, ptr %_3.i monotonic, align 4
  %1 = load atomic i32, ptr %0 monotonic, align 4
  ret i32 %1
}

; core::ptr::drop_in_place<std::thread::Builder::spawn_unchecked_<litmus::parallel<2_usize>::{{closure}}::{{closure}}::{{closure}},u32>::{{closure}}>
; Function Attrs: nounwind nonlazybind
define internal void @"_ZN4core3ptr220drop_in_place$LT$std..thread..Builder..spawn_unchecked_$LT$litmus..parallel$LT$2_usize$GT$..$u7b$$u7b$closure$u7d$$u7d$..$u7b$$u7b$closure$u7d$$u7d$..$u7b$$u7b$closure$u7d$$u7d$$C$u32$GT$..$u7b$$u7b$closure$u7d$$u7d$$GT$17h66b8785cbb6e3610E"(ptr noalias noundef align 8 dereferenceable(72) %_1) unnamed_addr #0 {
start:
  tail call void @llvm.experimental.noalias.scope.decl(metadata !98)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !101)
  %_2.i.i = load i64, ptr %_1, align 8, !range !51, !alias.scope !104, !noundef !7
  %0 = icmp eq i64 %_2.i.i, 0
  br i1 %0, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit", label %bb2.i.i

bb2.i.i:                                          ; preds = %start
  %1 = getelementptr inbounds i8, ptr %_1, i64 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !105)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !108)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !111)
  %self1.i.i.i.i.i = load ptr, ptr %1, align 8, !alias.scope !114, !nonnull !7, !noundef !7
  %2 = atomicrmw sub ptr %self1.i.i.i.i.i, i64 1 release, align 8, !noalias !114
  %3 = icmp eq i64 %2, 1
  br i1 %3, label %bb2.i.i.i.i.i, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit"

bb2.i.i.i.i.i:                                    ; preds = %bb2.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %1) #15
  br label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit"

"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit": ; preds = %start, %bb2.i.i, %bb2.i.i.i.i.i
  %4 = getelementptr inbounds i8, ptr %_1, i64 16
  %5 = getelementptr inbounds i8, ptr %_1, i64 40
; call <std::thread::spawnhook::SpawnHooks as core::ops::drop::Drop>::drop
  tail call void @"_ZN76_$LT$std..thread..spawnhook..SpawnHooks$u20$as$u20$core..ops..drop..Drop$GT$4drop17h5bde410cd80307a3E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %5) #15
  tail call void @llvm.experimental.noalias.scope.decl(metadata !115)
  %6 = load ptr, ptr %5, align 8, !alias.scope !118, !noundef !7
  %7 = icmp eq ptr %6, null
  br i1 %7, label %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i", label %bb2.i.i.i

bb2.i.i.i:                                        ; preds = %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit"
  %8 = atomicrmw sub ptr %6, i64 1 release, align 8, !noalias !123
  %9 = icmp eq i64 %8, 1
  br i1 %9, label %bb2.i.i.i.i.i1, label %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i"

bb2.i.i.i.i.i1:                                   ; preds = %bb2.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17h33613c92da8f755bE"(ptr noalias noundef nonnull align 8 dereferenceable(8) %5) #15
  br label %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i"

"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i": ; preds = %bb2.i.i.i.i.i1, %bb2.i.i.i, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit"
  tail call void @llvm.experimental.noalias.scope.decl(metadata !128)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !131)
  %10 = getelementptr inbounds i8, ptr %_1, i64 24
  %self1.i.i.i = load ptr, ptr %10, align 8, !alias.scope !134, !nonnull !7, !noundef !7
  %11 = getelementptr inbounds i8, ptr %_1, i64 32
  %len.i.i.i = load i64, ptr %11, align 8, !alias.scope !134, !noundef !7
  tail call void @llvm.experimental.noalias.scope.decl(metadata !135)
  %_73.i.i.i.i = icmp eq i64 %len.i.i.i, 0
  br i1 %_73.i.i.i.i, label %"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E.exit", label %bb2.i.i.i.i

bb2.i.i.i.i:                                      ; preds = %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i", %"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i"
  %_3.sroa.0.04.i.i.i.i = phi i64 [ %12, %"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i" ], [ 0, %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i" ]
  %_6.i.i.i.i = getelementptr inbounds [0 x %"alloc::boxed::Box<dyn core::ops::function::FnOnce() + core::marker::Send>"], ptr %self1.i.i.i, i64 0, i64 %_3.sroa.0.04.i.i.i.i
  %12 = add nuw i64 %_3.sroa.0.04.i.i.i.i, 1
  tail call void @llvm.experimental.noalias.scope.decl(metadata !138)
  %13 = getelementptr inbounds i8, ptr %_6.i.i.i.i, i64 8
  %_6.1.i.i.i.i.i = load ptr, ptr %13, align 8, !alias.scope !141, !noalias !142, !nonnull !7, !align !26, !noundef !7
  %14 = load ptr, ptr %_6.1.i.i.i.i.i, align 8, !invariant.load !7, !noalias !143
  %.not.i.i.i.i.i = icmp eq ptr %14, null
  br i1 %.not.i.i.i.i.i, label %bb2.i.i.i.i1.i, label %is_not_null.i.i.i.i.i

is_not_null.i.i.i.i.i:                            ; preds = %bb2.i.i.i.i
  %_6.0.i.i.i.i.i = load ptr, ptr %_6.i.i.i.i, align 8, !alias.scope !141, !noalias !142, !noundef !7
  tail call void %14(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i) #15, !noalias !143
  br label %bb2.i.i.i.i1.i

bb2.i.i.i.i1.i:                                   ; preds = %is_not_null.i.i.i.i.i, %bb2.i.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !144)
  %ptr.0.i.i.i.i.i.i = load ptr, ptr %_6.i.i.i.i, align 8, !alias.scope !147, !noalias !142, !nonnull !7, !noundef !7
  %15 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i, i64 8
  %16 = load i64, ptr %15, align 8, !range !32, !invariant.load !7, !noalias !148
  %17 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i, i64 16
  %18 = load i64, ptr %17, align 8, !range !34, !invariant.load !7, !noalias !148
  %19 = icmp ult i64 %18, -9223372036854775807
  tail call void @llvm.assume(i1 %19)
  %20 = icmp eq i64 %16, 0
  br i1 %20, label %"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i", label %bb1.i.i.i.i.i.i

bb1.i.i.i.i.i.i:                                  ; preds = %bb2.i.i.i.i1.i
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i, i64 noundef %16, i64 noundef %18) #15, !noalias !148
  br label %"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i"

"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i": ; preds = %bb1.i.i.i.i.i.i, %bb2.i.i.i.i1.i
  %_7.i.i.i.i = icmp eq i64 %12, %len.i.i.i
  br i1 %_7.i.i.i.i, label %"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E.exit", label %bb2.i.i.i.i

"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E.exit": ; preds = %"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE.exit.i.i.i.i", %"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E.exit.i"
; call alloc::raw_vec::RawVecInner<A>::deallocate
  tail call void @"_ZN5alloc7raw_vec20RawVecInner$LT$A$GT$10deallocate17h62ddace893d7abbbE"(ptr noalias noundef nonnull align 8 dereferenceable(16) %4, i64 noundef 8, i64 noundef 16) #15
  %21 = getelementptr inbounds i8, ptr %_1, i64 48
  tail call void @llvm.experimental.noalias.scope.decl(metadata !149)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !152)
  %self1.i.i = load ptr, ptr %21, align 8, !alias.scope !155, !nonnull !7, !noundef !7
  %22 = atomicrmw sub ptr %self1.i.i, i64 1 release, align 8, !noalias !155
  %23 = icmp eq i64 %22, 1
  br i1 %23, label %bb2.i.i2, label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit"

bb2.i.i2:                                         ; preds = %"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E.exit"
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %21) #15
  br label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit"

"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit": ; preds = %"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E.exit", %bb2.i.i2
  ret void
}

; core::ptr::drop_in_place<std::io::error::Error>
; Function Attrs: nounwind nonlazybind
define internal void @"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(8) %_1) unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  tail call void @llvm.experimental.noalias.scope.decl(metadata !156)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !159)
  %_3.i.i = load ptr, ptr %_1, align 8, !alias.scope !162, !nonnull !7, !noundef !7
  %0 = ptrtoint ptr %_3.i.i to i64
  %_5.i.i.i = and i64 %0, 3
  %switch.i.i = icmp eq i64 %_5.i.i.i, 1
  %spec.select.idx.i.i = sext i1 %switch.i.i to i64
  %spec.select.i.i = getelementptr i8, ptr %_3.i.i, i64 %spec.select.idx.i.i
  br i1 %switch.i.i, label %bb2.i1.i.i, label %"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE.exit"

bb2.i1.i.i:                                       ; preds = %start
  tail call void @llvm.experimental.noalias.scope.decl(metadata !163)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !166)
  %1 = getelementptr inbounds i8, ptr %spec.select.i.i, i64 8
  %_6.1.i.i.i.i.i.i = load ptr, ptr %1, align 8, !alias.scope !169, !noalias !170, !nonnull !7, !align !26, !noundef !7
  %2 = load ptr, ptr %_6.1.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !175
  %.not.i.i.i.i.i.i = icmp eq ptr %2, null
  br i1 %.not.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i:                          ; preds = %bb2.i1.i.i
  %_6.0.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i, align 8, !alias.scope !169, !noalias !170, !noundef !7
  tail call void %2(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i) #15, !noalias !175
  br label %bb2.i.i.i.i.i.i

bb2.i.i.i.i.i.i:                                  ; preds = %is_not_null.i.i.i.i.i.i, %bb2.i1.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !176)
  %ptr.0.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i, align 8, !alias.scope !179, !noalias !170, !nonnull !7, !noundef !7
  %3 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i, i64 8
  %4 = load i64, ptr %3, align 8, !range !32, !invariant.load !7, !noalias !180
  %5 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i, i64 16
  %6 = load i64, ptr %5, align 8, !range !34, !invariant.load !7, !noalias !180
  %7 = icmp ult i64 %6, -9223372036854775807
  tail call void @llvm.assume(i1 %7)
  %8 = icmp eq i64 %4, 0
  br i1 %8, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i", label %bb1.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i:                                ; preds = %bb2.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i, i64 noundef %4, i64 noundef %6) #15, !noalias !180
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i": ; preds = %bb1.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %spec.select.i.i, i64 noundef 24, i64 noundef 8) #15, !noalias !181
  br label %"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE.exit"

"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE.exit": ; preds = %start, %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i"
  ret void
}

; core::ptr::drop_in_place<core::result::Result<(),std::io::error::Error>>
; Function Attrs: nounwind nonlazybind
define internal fastcc void @"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(8) %_1) unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  %0 = load ptr, ptr %_1, align 8, !noundef !7
  %1 = icmp eq ptr %0, null
  br i1 %1, label %bb1, label %bb2

bb1:                                              ; preds = %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i", %bb2, %start
  ret void

bb2:                                              ; preds = %start
  %2 = ptrtoint ptr %0 to i64
  %_5.i.i.i.i = and i64 %2, 3
  %switch.i.i.i = icmp eq i64 %_5.i.i.i.i, 1
  %spec.select.idx.i.i.i = sext i1 %switch.i.i.i to i64
  %spec.select.i.i.i = getelementptr i8, ptr %0, i64 %spec.select.idx.i.i.i
  br i1 %switch.i.i.i, label %bb2.i1.i.i.i, label %bb1

bb2.i1.i.i.i:                                     ; preds = %bb2
  tail call void @llvm.experimental.noalias.scope.decl(metadata !184)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !187)
  %3 = getelementptr inbounds i8, ptr %spec.select.i.i.i, i64 8
  %_6.1.i.i.i.i.i.i.i = load ptr, ptr %3, align 8, !alias.scope !190, !noalias !191, !nonnull !7, !align !26, !noundef !7
  %4 = load ptr, ptr %_6.1.i.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !202
  %.not.i.i.i.i.i.i.i = icmp eq ptr %4, null
  br i1 %.not.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i.i:                        ; preds = %bb2.i1.i.i.i
  %_6.0.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i, align 8, !alias.scope !190, !noalias !191, !noundef !7
  tail call void %4(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i.i) #15, !noalias !202
  br label %bb2.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i:                                ; preds = %is_not_null.i.i.i.i.i.i.i, %bb2.i1.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !203)
  %ptr.0.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i, align 8, !alias.scope !206, !noalias !191, !nonnull !7, !noundef !7
  %5 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i, i64 8
  %6 = load i64, ptr %5, align 8, !range !32, !invariant.load !7, !noalias !207
  %7 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i, i64 16
  %8 = load i64, ptr %7, align 8, !range !34, !invariant.load !7, !noalias !207
  %9 = icmp ult i64 %8, -9223372036854775807
  tail call void @llvm.assume(i1 %9)
  %10 = icmp eq i64 %6, 0
  br i1 %10, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i", label %bb1.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i:                              ; preds = %bb2.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i.i, i64 noundef %6, i64 noundef %8) #15, !noalias !207
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i": ; preds = %bb1.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %spec.select.i.i.i, i64 noundef 24, i64 noundef 8) #15, !noalias !208
  br label %bb1
}

; core::ptr::drop_in_place<alloc::boxed::Box<dyn core::any::Any+core::marker::Send>>
; Function Attrs: nounwind nonlazybind
define internal void @"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(16) %_1) unnamed_addr #0 {
start:
  %0 = getelementptr inbounds i8, ptr %_1, i64 8
  %_6.1 = load ptr, ptr %0, align 8, !nonnull !7, !align !26, !noundef !7
  %1 = load ptr, ptr %_6.1, align 8, !invariant.load !7
  %.not = icmp eq ptr %1, null
  br i1 %.not, label %bb2, label %is_not_null

is_not_null:                                      ; preds = %start
  %_6.0 = load ptr, ptr %_1, align 8, !noundef !7
  tail call void %1(ptr noundef nonnull align 1 %_6.0) #15
  br label %bb2

bb2:                                              ; preds = %is_not_null, %start
  tail call void @llvm.experimental.noalias.scope.decl(metadata !211)
  %ptr.0.i = load ptr, ptr %_1, align 8, !alias.scope !211, !nonnull !7, !noundef !7
  %2 = getelementptr inbounds i8, ptr %_6.1, i64 8
  %3 = load i64, ptr %2, align 8, !range !32, !invariant.load !7, !noalias !211
  %4 = getelementptr inbounds i8, ptr %_6.1, i64 16
  %5 = load i64, ptr %4, align 8, !range !34, !invariant.load !7, !noalias !211
  %6 = icmp ult i64 %5, -9223372036854775807
  tail call void @llvm.assume(i1 %6)
  %7 = icmp eq i64 %3, 0
  br i1 %7, label %"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E.exit", label %bb1.i

bb1.i:                                            ; preds = %bb2
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i, i64 noundef %3, i64 noundef %5) #15, !noalias !211
  br label %"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E.exit"

"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E.exit": ; preds = %bb2, %bb1.i
  ret void
}

; core::ptr::drop_in_place<std::io::Write::write_fmt::Adapter<std::sys::pal::unix::stdio::Stderr>>
; Function Attrs: nounwind nonlazybind
define internal void @"_ZN4core3ptr97drop_in_place$LT$std..io..Write..write_fmt..Adapter$LT$std..sys..pal..unix..stdio..Stderr$GT$$GT$17h100e227ea3a6796bE"(ptr noalias nocapture noundef readonly align 8 dereferenceable(16) %_1) unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  %0 = getelementptr inbounds i8, ptr %_1, i64 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !214)
  %1 = load ptr, ptr %0, align 8, !alias.scope !214, !noundef !7
  %2 = icmp eq ptr %1, null
  br i1 %2, label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit", label %bb2.i

bb2.i:                                            ; preds = %start
  %3 = ptrtoint ptr %1 to i64
  %_5.i.i.i.i.i = and i64 %3, 3
  %switch.i.i.i.i = icmp eq i64 %_5.i.i.i.i.i, 1
  %spec.select.idx.i.i.i.i = sext i1 %switch.i.i.i.i to i64
  %spec.select.i.i.i.i = getelementptr i8, ptr %1, i64 %spec.select.idx.i.i.i.i
  br i1 %switch.i.i.i.i, label %bb2.i1.i.i.i.i, label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit"

bb2.i1.i.i.i.i:                                   ; preds = %bb2.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !217)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !220)
  %4 = getelementptr inbounds i8, ptr %spec.select.i.i.i.i, i64 8
  %_6.1.i.i.i.i.i.i.i.i = load ptr, ptr %4, align 8, !alias.scope !223, !noalias !224, !nonnull !7, !align !26, !noundef !7
  %5 = load ptr, ptr %_6.1.i.i.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !235
  %.not.i.i.i.i.i.i.i.i = icmp eq ptr %5, null
  br i1 %.not.i.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i.i.i:                      ; preds = %bb2.i1.i.i.i.i
  %_6.0.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !223, !noalias !224, !noundef !7
  tail call void %5(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i.i.i) #15, !noalias !235
  br label %bb2.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i:                              ; preds = %is_not_null.i.i.i.i.i.i.i.i, %bb2.i1.i.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !236)
  %ptr.0.i.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !239, !noalias !224, !nonnull !7, !noundef !7
  %6 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 8
  %7 = load i64, ptr %6, align 8, !range !32, !invariant.load !7, !noalias !240
  %8 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 16
  %9 = load i64, ptr %8, align 8, !range !34, !invariant.load !7, !noalias !240
  %10 = icmp ult i64 %9, -9223372036854775807
  tail call void @llvm.assume(i1 %10)
  %11 = icmp eq i64 %7, 0
  br i1 %11, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i", label %bb1.i.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i.i:                            ; preds = %bb2.i.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i.i.i, i64 noundef %7, i64 noundef %9) #15, !noalias !240
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i": ; preds = %bb1.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %spec.select.i.i.i.i, i64 noundef 24, i64 noundef 8) #15, !noalias !241
  br label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit"

"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit": ; preds = %start, %bb2.i, %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i"
  ret void
}

; alloc::sync::Arc<T,A>::drop_slow
; Function Attrs: noinline nounwind nonlazybind
define internal fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(8) %self) unnamed_addr #2 personality ptr @rust_eh_personality {
start:
  %_3 = load ptr, ptr %self, align 8, !nonnull !7, !noundef !7
  %_6 = getelementptr inbounds i8, ptr %_3, i64 16
  tail call void @llvm.experimental.noalias.scope.decl(metadata !244)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !247)
  %0 = getelementptr inbounds i8, ptr %_3, i64 24
  %_5.i.i = load i64, ptr %0, align 8, !range !51, !alias.scope !250, !noundef !7
  %trunc.i.i = trunc nuw i64 %_5.i.i to i1
  %1 = getelementptr inbounds i8, ptr %_3, i64 32
  %2 = load ptr, ptr %1, align 8, !alias.scope !250
  %3 = icmp ne ptr %2, null
  %or.cond.not.i.i = select i1 %trunc.i.i, i1 %3, i1 false
  tail call void @llvm.experimental.noalias.scope.decl(metadata !251)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !254)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !257)
  %4 = icmp eq i64 %_5.i.i, 0
  br i1 %4, label %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i, label %bb2.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i:                                ; preds = %start
  tail call void @llvm.experimental.noalias.scope.decl(metadata !260)
  %5 = icmp eq ptr %2, null
  br i1 %5, label %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i, label %bb2.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i:                              ; preds = %bb2.i.i.i.i.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !263)
  %6 = getelementptr inbounds i8, ptr %_3, i64 40
  %_6.1.i.i.i.i.i.i.i.i.i = load ptr, ptr %6, align 8, !alias.scope !266, !noalias !267, !nonnull !7, !align !26, !noundef !7
  %7 = load ptr, ptr %_6.1.i.i.i.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !270
  %.not.i.i.i.i.i.i.i.i.i = icmp eq ptr %7, null
  br i1 %.not.i.i.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i.i.i.i:                    ; preds = %bb2.i.i.i.i.i.i.i.i
  tail call void %7(ptr noundef nonnull align 1 %2) #15, !noalias !270
  br label %bb2.i.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i.i:                            ; preds = %is_not_null.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i
  %8 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i.i, i64 8
  %9 = load i64, ptr %8, align 8, !range !32, !invariant.load !7, !noalias !271
  %10 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i.i, i64 16
  %11 = load i64, ptr %10, align 8, !range !34, !invariant.load !7, !noalias !271
  %12 = icmp ult i64 %11, -9223372036854775807
  tail call void @llvm.assume(i1 %12)
  %13 = icmp eq i64 %9, 0
  br i1 %13, label %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i, label %bb1.i.i.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i.i.i:                          ; preds = %bb2.i.i.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %2, i64 noundef %9, i64 noundef %11) #15, !noalias !271
  br label %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i

_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i: ; preds = %bb1.i.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i, %start
  store i64 0, ptr %0, align 8, !alias.scope !274, !noalias !267
  %14 = load ptr, ptr %_6, align 8, !alias.scope !244, !noundef !7
  %15 = icmp eq ptr %14, null
  br i1 %15, label %"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i", label %bb10.i.i

bb10.i.i:                                         ; preds = %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i
  %_21.i.i = getelementptr inbounds i8, ptr %14, i64 16
; call std::thread::scoped::ScopeData::decrement_num_running_threads
  tail call void @_ZN3std6thread6scoped9ScopeData29decrement_num_running_threads17hefd38726d9cd8ea6E(ptr noundef nonnull align 8 %_21.i.i, i1 noundef zeroext %or.cond.not.i.i) #15, !noalias !250
  %16 = atomicrmw sub ptr %14, i64 1 release, align 8, !noalias !275
  %17 = icmp eq i64 %16, 1
  br i1 %17, label %bb2.i.i.i.i, label %"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i"

bb2.i.i.i.i:                                      ; preds = %bb10.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hc2c53821e748a6edE"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %_6) #15
  br label %"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i"

"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i": ; preds = %bb2.i.i.i.i, %bb10.i.i, %_ZN3std9panicking3try7do_call17h99f96ab53c933af8E.exit.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !282)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !285)
  %_2.i.i.i = load i64, ptr %0, align 8, !range !51, !alias.scope !288, !noundef !7
  %18 = icmp eq i64 %_2.i.i.i, 0
  br i1 %18, label %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit", label %bb2.i.i.i

bb2.i.i.i:                                        ; preds = %"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i"
  tail call void @llvm.experimental.noalias.scope.decl(metadata !289)
  %19 = load ptr, ptr %1, align 8, !alias.scope !292, !noundef !7
  %20 = icmp eq ptr %19, null
  br i1 %20, label %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit", label %bb2.i.i.i1.i

bb2.i.i.i1.i:                                     ; preds = %bb2.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !293)
  %21 = getelementptr inbounds i8, ptr %_3, i64 40
  %_6.1.i.i.i.i.i = load ptr, ptr %21, align 8, !alias.scope !296, !nonnull !7, !align !26, !noundef !7
  %22 = load ptr, ptr %_6.1.i.i.i.i.i, align 8, !invariant.load !7, !noalias !296
  %.not.i.i.i.i.i = icmp eq ptr %22, null
  br i1 %.not.i.i.i.i.i, label %bb2.i.i.i.i.i, label %is_not_null.i.i.i.i.i

is_not_null.i.i.i.i.i:                            ; preds = %bb2.i.i.i1.i
  tail call void %22(ptr noundef nonnull align 1 %19) #15, !noalias !296
  br label %bb2.i.i.i.i.i

bb2.i.i.i.i.i:                                    ; preds = %is_not_null.i.i.i.i.i, %bb2.i.i.i1.i
  %23 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i, i64 8
  %24 = load i64, ptr %23, align 8, !range !32, !invariant.load !7, !noalias !297
  %25 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i, i64 16
  %26 = load i64, ptr %25, align 8, !range !34, !invariant.load !7, !noalias !297
  %27 = icmp ult i64 %26, -9223372036854775807
  tail call void @llvm.assume(i1 %27)
  %28 = icmp eq i64 %24, 0
  br i1 %28, label %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit", label %bb1.i.i.i.i.i.i

bb1.i.i.i.i.i.i:                                  ; preds = %bb2.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %19, i64 noundef %24, i64 noundef %26) #15, !noalias !297
  br label %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit"

"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit": ; preds = %"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E.exit.i", %bb2.i.i.i, %bb2.i.i.i.i.i, %bb1.i.i.i.i.i.i
  %_15.i.i = icmp eq ptr %_3, inttoptr (i64 -1 to ptr)
  br i1 %_15.i.i, label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE.exit", label %bb7.i.i

bb7.i.i:                                          ; preds = %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit"
  %_18.i.i = getelementptr inbounds i8, ptr %_3, i64 8
  %29 = atomicrmw sub ptr %_18.i.i, i64 1 release, align 8, !noalias !300
  %30 = icmp eq i64 %29, 1
  br i1 %30, label %bb1.i.i, label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE.exit"

bb1.i.i:                                          ; preds = %bb7.i.i
  fence acquire
  tail call void @__rust_dealloc(ptr noundef %_3, i64 noundef 48, i64 noundef 8) #15, !noalias !300
  br label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE.exit"

"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE.exit": ; preds = %"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E.exit", %bb7.i.i, %bb1.i.i
  ret void
}

; alloc::sync::Arc<T,A>::drop_slow
; Function Attrs: noinline nounwind nonlazybind
define internal fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hc2c53821e748a6edE"(ptr noalias nocapture noundef readonly align 8 dereferenceable(8) %self) unnamed_addr #2 personality ptr @rust_eh_personality {
start:
  %_3 = load ptr, ptr %self, align 8, !nonnull !7, !noundef !7
  %_6 = getelementptr inbounds i8, ptr %_3, i64 16
  tail call void @llvm.experimental.noalias.scope.decl(metadata !305)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !308)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !311)
  %_2.i.i.i = load i64, ptr %_6, align 8, !range !51, !alias.scope !314, !noundef !7
  %0 = icmp eq i64 %_2.i.i.i, 0
  br i1 %0, label %"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit", label %bb2.i.i.i

bb2.i.i.i:                                        ; preds = %start
  %1 = getelementptr inbounds i8, ptr %_3, i64 24
  tail call void @llvm.experimental.noalias.scope.decl(metadata !315)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !318)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !321)
  %self1.i.i.i.i.i.i = load ptr, ptr %1, align 8, !alias.scope !324, !nonnull !7, !noundef !7
  %2 = atomicrmw sub ptr %self1.i.i.i.i.i.i, i64 1 release, align 8, !noalias !324
  %3 = icmp eq i64 %2, 1
  br i1 %3, label %bb2.i.i.i.i.i.i, label %"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit"

bb2.i.i.i.i.i.i:                                  ; preds = %bb2.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  tail call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %1) #15
  br label %"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit"

"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit": ; preds = %start, %bb2.i.i.i, %bb2.i.i.i.i.i.i
  %_15.i.i = icmp eq ptr %_3, inttoptr (i64 -1 to ptr)
  br i1 %_15.i.i, label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E.exit", label %bb7.i.i

bb7.i.i:                                          ; preds = %"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit"
  %_18.i.i = getelementptr inbounds i8, ptr %_3, i64 8
  %4 = atomicrmw sub ptr %_18.i.i, i64 1 release, align 8, !noalias !325
  %5 = icmp eq i64 %4, 1
  br i1 %5, label %bb1.i.i, label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E.exit"

bb1.i.i:                                          ; preds = %bb7.i.i
  fence acquire
  tail call void @__rust_dealloc(ptr noundef %_3, i64 noundef 48, i64 noundef 8) #15, !noalias !325
  br label %"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E.exit"

"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E.exit": ; preds = %"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E.exit", %bb7.i.i, %bb1.i.i
  ret void
}

; <alloc::boxed::Box<T,A> as core::fmt::Debug>::fmt
; Function Attrs: nounwind nonlazybind
define internal noundef zeroext i1 @"_ZN67_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..fmt..Debug$GT$3fmt17h0b5b2cf5d3705644E"(ptr noalias nocapture noundef readonly align 8 dereferenceable(16) %self, ptr noalias noundef align 8 dereferenceable(64) %f) unnamed_addr #0 {
start:
  %_4.0 = load ptr, ptr %self, align 8, !nonnull !7, !align !330, !noundef !7
  %0 = getelementptr inbounds i8, ptr %self, i64 8
  %_4.1 = load ptr, ptr %0, align 8, !nonnull !7, !align !26, !noundef !7
; call <dyn core::any::Any+core::marker::Send as core::fmt::Debug>::fmt
  %_0 = tail call noundef zeroext i1 @"_ZN82_$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$u20$as$u20$core..fmt..Debug$GT$3fmt17hb5b619b3e3914e54E"(ptr noundef nonnull align 1 %_4.0, ptr noalias noundef nonnull readonly align 8 dereferenceable(32) %_4.1, ptr noalias noundef nonnull align 8 dereferenceable(64) %f) #15
  ret i1 %_0
}

; <std::io::Write::write_fmt::Adapter<T> as core::fmt::Write>::write_str
; Function Attrs: nounwind nonlazybind
define internal noundef zeroext i1 @"_ZN80_$LT$std..io..Write..write_fmt..Adapter$LT$T$GT$$u20$as$u20$core..fmt..Write$GT$9write_str17h9df43a67ecf89986E"(ptr noalias nocapture noundef align 8 dereferenceable(16) %self, ptr noalias noundef nonnull readonly align 1 %s.0, i64 noundef %s.1) unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  %_8 = load ptr, ptr %self, align 8, !nonnull !7, !align !330, !noundef !7
  %0 = icmp eq i64 %s.1, 0
  br i1 %0, label %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit, label %bb3.i

bb3.i:                                            ; preds = %start, %bb16.i
  %buf.sroa.0.012.i = phi ptr [ %buf.sroa.0.1.i, %bb16.i ], [ %s.0, %start ]
  %buf.sroa.5.011.i = phi i64 [ %buf.sroa.5.1.i, %bb16.i ], [ %s.1, %start ]
; call <std::sys::pal::unix::stdio::Stderr as std::io::Write>::write
  %1 = tail call { i64, ptr } @"_ZN69_$LT$std..sys..pal..unix..stdio..Stderr$u20$as$u20$std..io..Write$GT$5write17h6921026c8f6e3aa7E"(ptr noalias noundef nonnull align 1 %_8, ptr noalias noundef nonnull readonly align 1 %buf.sroa.0.012.i, i64 noundef %buf.sroa.5.011.i) #15
  %2 = extractvalue { i64, ptr } %1, 0
  %3 = extractvalue { i64, ptr } %1, 1
  %4 = ptrtoint ptr %3 to i64
  %switch.i = icmp eq i64 %2, 0
  br i1 %switch.i, label %bb6.i, label %bb7.i

bb6.i:                                            ; preds = %bb3.i
  %5 = icmp eq ptr %3, null
  br i1 %5, label %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit, label %bb8.i

bb7.i:                                            ; preds = %bb3.i
  %_5.i.i.i = and i64 %4, 3
  switch i64 %_5.i.i.i, label %default.unreachable [
    i64 2, label %bb5.i.i.i
    i64 3, label %bb4.i.i.i
    i64 0, label %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i
    i64 1, label %bb2.i.i.i
  ]

default.unreachable:                              ; preds = %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i, %bb7.i
  unreachable

bb5.i.i.i:                                        ; preds = %bb7.i
  %_7.i.mask.i.i = and i64 %4, -4294967296
  %6 = icmp eq i64 %_7.i.mask.i.i, 17179869184
  br label %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i

bb4.i.i.i:                                        ; preds = %bb7.i
  %_10.i.mask.i.i = and i64 %4, -4294967296
  %cond.i.i = icmp eq i64 %_10.i.mask.i.i, 150323855360
  br label %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i

bb2.i.i.i:                                        ; preds = %bb7.i
  %7 = getelementptr i8, ptr %3, i64 -1
  br label %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i

_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i: ; preds = %bb2.i.i.i, %bb4.i.i.i, %bb5.i.i.i, %bb7.i
  %_2.sroa.97.0.i.i = phi i1 [ undef, %bb2.i.i.i ], [ %6, %bb5.i.i.i ], [ undef, %bb7.i ], [ undef, %bb4.i.i.i ]
  %_2.sroa.11.0.i.i = phi ptr [ %7, %bb2.i.i.i ], [ undef, %bb5.i.i.i ], [ %3, %bb7.i ], [ undef, %bb4.i.i.i ]
  %8 = phi i1 [ undef, %bb2.i.i.i ], [ undef, %bb5.i.i.i ], [ undef, %bb7.i ], [ %cond.i.i, %bb4.i.i.i ]
  %_2.sroa.0.0.i.i = phi i8 [ 3, %bb2.i.i.i ], [ 0, %bb5.i.i.i ], [ 2, %bb7.i ], [ 1, %bb4.i.i.i ]
  switch i8 %_2.sroa.0.0.i.i, label %default.unreachable [
    i8 0, label %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i
    i8 1, label %bb3.i.i
    i8 2, label %bb2.i.i
    i8 3, label %bb4.i.i
  ]

bb3.i.i:                                          ; preds = %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i
  br label %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i

bb2.i.i:                                          ; preds = %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i
  %9 = icmp ne ptr %_2.sroa.11.0.i.i, null
  tail call void @llvm.assume(i1 %9)
  %10 = getelementptr inbounds i8, ptr %_2.sroa.11.0.i.i, i64 16
  %11 = load i8, ptr %10, align 8, !range !331, !noalias !332, !noundef !7
  %12 = icmp eq i8 %11, 35
  br label %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i

bb4.i.i:                                          ; preds = %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i
  %13 = icmp ne ptr %_2.sroa.11.0.i.i, null
  tail call void @llvm.assume(i1 %13)
  %14 = getelementptr inbounds i8, ptr %_2.sroa.11.0.i.i, i64 16
  %15 = load i8, ptr %14, align 8, !range !331, !noalias !332, !noundef !7
  %16 = icmp eq i8 %15, 35
  br label %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i

_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i: ; preds = %bb4.i.i, %bb2.i.i, %bb3.i.i, %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i
  %_0.sroa.0.0.in.i.i = phi i1 [ %16, %bb4.i.i ], [ %12, %bb2.i.i ], [ %8, %bb3.i.i ], [ %_2.sroa.97.0.i.i, %_ZN3std2io5error14repr_bitpacked11decode_repr17h14b33be50608e1e5E.exit.i.i ]
  br i1 %_0.sroa.0.0.in.i.i, label %bb18.i, label %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit

bb8.i:                                            ; preds = %bb6.i
  %_3.i.i = icmp ult i64 %buf.sroa.5.011.i, %4
  br i1 %_3.i.i, label %bb1.i.i, label %"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E.exit.i", !prof !335

bb1.i.i:                                          ; preds = %bb8.i
; call core::slice::index::slice_start_index_len_fail
  tail call void @_ZN4core5slice5index26slice_start_index_len_fail17h26ddef9fe4f35a15E(i64 noundef %4, i64 noundef %buf.sroa.5.011.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_9cc5786e2699328d8714a1a538449eca) #16, !noalias !336
  unreachable

"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E.exit.i": ; preds = %bb8.i
  %new_len.i.i = sub nuw i64 %buf.sroa.5.011.i, %4
  %ptr.i.i = getelementptr inbounds i8, ptr %buf.sroa.0.012.i, i64 %4
  br label %bb18.i

bb18.i:                                           ; preds = %"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E.exit.i", %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i
  %buf.sroa.5.1.i = phi i64 [ %buf.sroa.5.011.i, %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i ], [ %new_len.i.i, %"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E.exit.i" ]
  %buf.sroa.0.1.i = phi ptr [ %buf.sroa.0.012.i, %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i ], [ %ptr.i.i, %"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E.exit.i" ]
  %trunc.i = trunc nuw i64 %2 to i1
  br i1 %trunc.i, label %bb17.i, label %bb16.i

bb17.i:                                           ; preds = %bb18.i
  %_5.i.i.i.i.i = and i64 %4, 3
  %switch.i.i.i.i = icmp eq i64 %_5.i.i.i.i.i, 1
  %spec.select.idx.i.i.i.i = sext i1 %switch.i.i.i.i to i64
  %spec.select.i.i.i.i = getelementptr i8, ptr %3, i64 %spec.select.idx.i.i.i.i
  br i1 %switch.i.i.i.i, label %bb2.i1.i.i.i.i, label %bb16.i

bb2.i1.i.i.i.i:                                   ; preds = %bb17.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !339)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !342)
  %17 = getelementptr inbounds i8, ptr %spec.select.i.i.i.i, i64 8
  %_6.1.i.i.i.i.i.i.i.i = load ptr, ptr %17, align 8, !alias.scope !345, !noalias !346, !nonnull !7, !align !26, !noundef !7
  %18 = load ptr, ptr %_6.1.i.i.i.i.i.i.i.i, align 8, !invariant.load !7, !noalias !357
  %.not.i.i.i.i.i.i.i.i = icmp eq ptr %18, null
  br i1 %.not.i.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i.i, label %is_not_null.i.i.i.i.i.i.i.i

is_not_null.i.i.i.i.i.i.i.i:                      ; preds = %bb2.i1.i.i.i.i
  %_6.0.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !345, !noalias !346, !noundef !7
  tail call void %18(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i.i.i) #15, !noalias !357
  br label %bb2.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i:                              ; preds = %is_not_null.i.i.i.i.i.i.i.i, %bb2.i1.i.i.i.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !358)
  %ptr.0.i.i.i.i.i.i.i.i.i = load ptr, ptr %spec.select.i.i.i.i, align 8, !alias.scope !361, !noalias !346, !nonnull !7, !noundef !7
  %19 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 8
  %20 = load i64, ptr %19, align 8, !range !32, !invariant.load !7, !noalias !362
  %21 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i, i64 16
  %22 = load i64, ptr %21, align 8, !range !34, !invariant.load !7, !noalias !362
  %23 = icmp ult i64 %22, -9223372036854775807
  tail call void @llvm.assume(i1 %23)
  %24 = icmp eq i64 %20, 0
  br i1 %24, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i", label %bb1.i.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i.i:                            ; preds = %bb2.i.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i.i.i, i64 noundef %20, i64 noundef %22) #15, !noalias !362
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i": ; preds = %bb1.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i
  tail call void @__rust_dealloc(ptr noundef %spec.select.i.i.i.i, i64 noundef 24, i64 noundef 8) #15, !noalias !363
  br label %bb16.i

bb16.i:                                           ; preds = %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i", %bb17.i, %bb18.i
  %25 = icmp eq i64 %buf.sroa.5.1.i, 0
  br i1 %25, label %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit, label %bb3.i

_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit: ; preds = %bb6.i, %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i, %bb16.i, %start
  %_0.sroa.0.0.i = phi ptr [ null, %start ], [ null, %bb16.i ], [ @alloc_0c6bd0c1dc63d8d7fb1eb0c800f5dec2, %bb6.i ], [ %3, %_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E.exit.i ]
  %26 = icmp ne ptr %_0.sroa.0.0.i, null
  br i1 %26, label %bb3, label %bb7

bb3:                                              ; preds = %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit
  %27 = getelementptr inbounds i8, ptr %self, i64 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !366)
  %28 = load ptr, ptr %27, align 8, !alias.scope !366, !noundef !7
  %29 = icmp eq ptr %28, null
  br i1 %29, label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit", label %bb2.i

bb2.i:                                            ; preds = %bb3
  %30 = ptrtoint ptr %28 to i64
  %_5.i.i.i.i.i1 = and i64 %30, 3
  %switch.i.i.i.i2 = icmp eq i64 %_5.i.i.i.i.i1, 1
  %spec.select.idx.i.i.i.i3 = sext i1 %switch.i.i.i.i2 to i64
  %spec.select.i.i.i.i4 = getelementptr i8, ptr %28, i64 %spec.select.idx.i.i.i.i3
  br i1 %switch.i.i.i.i2, label %bb2.i1.i.i.i.i5, label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit"

bb2.i1.i.i.i.i5:                                  ; preds = %bb2.i
  tail call void @llvm.experimental.noalias.scope.decl(metadata !369)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !372)
  %31 = getelementptr inbounds i8, ptr %spec.select.i.i.i.i4, i64 8
  %_6.1.i.i.i.i.i.i.i.i6 = load ptr, ptr %31, align 8, !alias.scope !375, !noalias !376, !nonnull !7, !align !26, !noundef !7
  %32 = load ptr, ptr %_6.1.i.i.i.i.i.i.i.i6, align 8, !invariant.load !7, !noalias !387
  %.not.i.i.i.i.i.i.i.i7 = icmp eq ptr %32, null
  br i1 %.not.i.i.i.i.i.i.i.i7, label %bb2.i.i.i.i.i.i.i.i10, label %is_not_null.i.i.i.i.i.i.i.i8

is_not_null.i.i.i.i.i.i.i.i8:                     ; preds = %bb2.i1.i.i.i.i5
  %_6.0.i.i.i.i.i.i.i.i9 = load ptr, ptr %spec.select.i.i.i.i4, align 8, !alias.scope !375, !noalias !376, !noundef !7
  tail call void %32(ptr noundef nonnull align 1 %_6.0.i.i.i.i.i.i.i.i9) #15, !noalias !387
  br label %bb2.i.i.i.i.i.i.i.i10

bb2.i.i.i.i.i.i.i.i10:                            ; preds = %is_not_null.i.i.i.i.i.i.i.i8, %bb2.i1.i.i.i.i5
  tail call void @llvm.experimental.noalias.scope.decl(metadata !388)
  %ptr.0.i.i.i.i.i.i.i.i.i11 = load ptr, ptr %spec.select.i.i.i.i4, align 8, !alias.scope !391, !noalias !376, !nonnull !7, !noundef !7
  %33 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i6, i64 8
  %34 = load i64, ptr %33, align 8, !range !32, !invariant.load !7, !noalias !392
  %35 = getelementptr inbounds i8, ptr %_6.1.i.i.i.i.i.i.i.i6, i64 16
  %36 = load i64, ptr %35, align 8, !range !34, !invariant.load !7, !noalias !392
  %37 = icmp ult i64 %36, -9223372036854775807
  tail call void @llvm.assume(i1 %37)
  %38 = icmp eq i64 %34, 0
  br i1 %38, label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i13", label %bb1.i.i.i.i.i.i.i.i.i12

bb1.i.i.i.i.i.i.i.i.i12:                          ; preds = %bb2.i.i.i.i.i.i.i.i10
  tail call void @__rust_dealloc(ptr noundef %ptr.0.i.i.i.i.i.i.i.i.i11, i64 noundef %34, i64 noundef %36) #15, !noalias !392
  br label %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i13"

"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i13": ; preds = %bb1.i.i.i.i.i.i.i.i.i12, %bb2.i.i.i.i.i.i.i.i10
  tail call void @__rust_dealloc(ptr noundef %spec.select.i.i.i.i4, i64 noundef 24, i64 noundef 8) #15, !noalias !393
  br label %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit"

"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit": ; preds = %bb3, %bb2.i, %"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E.exit.i.i.i.i.i13"
  store ptr %_0.sroa.0.0.i, ptr %27, align 8
  br label %bb7

bb7:                                              ; preds = %_ZN3std2io5Write9write_all17ha68d118bfc360243E.exit, %"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E.exit"
  ret i1 %26
}

; litmus::main
; Function Attrs: nounwind nonlazybind
define internal void @_ZN6litmus4main17haee0c62ed6814ec0E() unnamed_addr #0 personality ptr @rust_eh_personality {
start:
  %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [32 x i8], align 8
  %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [16 x i8], align 8
  %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [8 x i8], align 8
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [24 x i8], align 8
  %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [24 x i8], align 8
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [24 x i8], align 8
  %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [8 x i8], align 8
  %hooks.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [32 x i8], align 8
  %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [16 x i8], align 8
  %array.i.i.i.i.i.i.i.i.i.i.i.i.i = alloca [64 x i8], align 8
  %_3.i.i.i.i.i.i.i.i = alloca [64 x i8], align 8
  %_24.i.i.i.i = alloca [48 x i8], align 8
  %scope.i.i.i.i = alloca [8 x i8], align 8
  %state.i.i.i = alloca [12 x i8], align 4
  %_4.i.i = alloca [16 x i8], align 8
  %_3 = alloca [48 x i8], align 8
  call void @llvm.lifetime.start.p0(i64 16, ptr nonnull %_4.i.i)
  store ptr @_ZN4core3ops8function6FnOnce9call_once17h89094ef393f87988E, ptr %_4.i.i, align 8
  %0 = getelementptr inbounds i8, ptr %_4.i.i, i64 8
  store ptr @_ZN4core3ops8function6FnOnce9call_once17ha1648856331a4a7aE, ptr %0, align 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !396)
  call void @llvm.lifetime.start.p0(i64 12, ptr nonnull %state.i.i.i), !noalias !396
  store i32 0, ptr %state.i.i.i, align 4, !alias.scope !399, !noalias !396
  %1 = getelementptr inbounds i8, ptr %state.i.i.i, i64 4
  store i32 0, ptr %1, align 4, !alias.scope !399, !noalias !396
  %2 = getelementptr inbounds i8, ptr %state.i.i.i, i64 8
  store i32 0, ptr %2, align 4, !alias.scope !399, !noalias !396
  tail call void @llvm.experimental.noalias.scope.decl(metadata !402)
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %scope.i.i.i.i), !noalias !405
; call std::thread::current::current_or_unnamed
  %3 = tail call { i64, ptr } @_ZN3std6thread7current18current_or_unnamed17hea1f6208806b3f33E() #15, !noalias !405
  %4 = load volatile i8, ptr @__rust_no_alloc_shim_is_unstable, align 1, !noalias !407
  %_0.i.i.i.i.i.i.i = tail call noalias noundef align 8 dereferenceable_or_null(48) ptr @__rust_alloc(i64 noundef 48, i64 noundef 8) #15, !noalias !407
  %5 = icmp eq ptr %_0.i.i.i.i.i.i.i, null
  br i1 %5, label %bb2.i.i.i.i.i, label %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i

bb2.i.i.i.i.i:                                    ; preds = %start
; call alloc::alloc::handle_alloc_error
  tail call void @_ZN5alloc5alloc18handle_alloc_error17h350d9e939b3bb566E(i64 noundef 8, i64 noundef 48) #16, !noalias !407
  unreachable

_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i: ; preds = %start
  %_6.1.i.i.i.i = extractvalue { i64, ptr } %3, 1
  %_6.0.i.i.i.i = extractvalue { i64, ptr } %3, 0
  store i64 1, ptr %_0.i.i.i.i.i.i.i, align 8, !noalias !405
  %_29.sroa.4.0._0.i.i.i.sroa_idx.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i, i64 8
  store i64 1, ptr %_29.sroa.4.0._0.i.i.i.sroa_idx.i.i.i.i, align 8, !noalias !405
  %_29.sroa.5.0._0.i.i.i.sroa_idx.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i, i64 16
  store i64 %_6.0.i.i.i.i, ptr %_29.sroa.5.0._0.i.i.i.sroa_idx.i.i.i.i, align 8, !noalias !405
  %_29.sroa.6.0._0.i.i.i.sroa_idx.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i, i64 24
  store ptr %_6.1.i.i.i.i, ptr %_29.sroa.6.0._0.i.i.i.sroa_idx.i.i.i.i, align 8, !noalias !405
  %_29.sroa.7.0._0.i.i.i.sroa_idx.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i, i64 32
  store i64 0, ptr %_29.sroa.7.0._0.i.i.i.sroa_idx.i.i.i.i, align 8, !noalias !405
  %_29.sroa.8.0._0.i.i.i.sroa_idx.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i, i64 40
  store i8 0, ptr %_29.sroa.8.0._0.i.i.i.sroa_idx.i.i.i.i, align 8, !noalias !405
  store ptr %_0.i.i.i.i.i.i.i, ptr %scope.i.i.i.i, align 8, !noalias !405
  tail call void @llvm.experimental.noalias.scope.decl(metadata !410)
  call void @llvm.lifetime.start.p0(i64 64, ptr nonnull %_3.i.i.i.i.i.i.i.i)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !413)
  tail call void @llvm.experimental.noalias.scope.decl(metadata !416)
  call void @llvm.lifetime.start.p0(i64 64, ptr nonnull %array.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !419
  tail call void @llvm.experimental.noalias.scope.decl(metadata !442)
  %6 = getelementptr inbounds i8, ptr %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %7 = getelementptr inbounds i8, ptr %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  %8 = getelementptr inbounds i8, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %9 = getelementptr inbounds i8, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  %10 = getelementptr inbounds i8, ptr %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  br label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i:                  ; preds = %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i", %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i
  %_7.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %_4.i.i, %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i ], [ %_13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %guard.sroa.6.05.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ 0, %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i ], [ %_5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %_13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_7.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %_7.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !445, !noalias !446, !nonnull !7, !noundef !7
  %11 = atomicrmw add ptr %_0.i.i.i.i.i.i.i, i64 1 monotonic, align 8, !noalias !456
  %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp slt i64 %11, 0
  br i1 %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:      ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.start.p0(i64 32, ptr nonnull %hooks.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !456
  %12 = load atomic i64, ptr @"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$3MIN17h87d33a8d78062a94E" monotonic, align 8, !noalias !470
  %13 = icmp eq i64 %12, 0
  br i1 %13, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.start.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
; call std::env::_var_os
  call void @_ZN3std3env7_var_os17hbb62050143b06de0E(ptr noalias nocapture noundef nonnull sret([24 x i8]) align 8 dereferenceable(24) %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 1 @alloc_7a0078e56453c84a4274ce689b2bb39a, i64 noundef 14) #15, !noalias !470
  %14 = load i64, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !474, !noalias !470, !noundef !7
  %15 = icmp eq i64 %14, -9223372036854775808
  br i1 %15, label %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb8.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %16 = add i64 %12, -1
  br label %bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.end.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  br label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb8.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.start.p0(i64 24, ptr nonnull %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(24) %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noundef nonnull align 8 dereferenceable(24) %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 24, i1 false), !noalias !470
  call void @llvm.experimental.noalias.scope.decl(metadata !475)
  %self3.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %6, align 8, !alias.scope !475, !noalias !470, !nonnull !7, !noundef !7
  %len.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %7, align 8, !alias.scope !475, !noalias !470, !noundef !7
  call void @llvm.lifetime.start.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !478
; call std::sys::os_str::bytes::Slice::to_str
  call void @_ZN3std3sys6os_str5bytes5Slice6to_str17ha8ed898e7dac7d7aE(ptr noalias nocapture noundef nonnull sret([24 x i8]) align 8 dereferenceable(24) %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 1 %self3.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 noundef %len.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !478
  %_23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !noalias !478, !noundef !7
  %trunc.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = trunc nuw i64 %_23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i1
  br i1 %trunc.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb8.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %8, align 8, !noalias !478, !nonnull !7, !align !330, !noundef !7
  %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %9, align 8, !noalias !478, !noundef !7
  call void @llvm.lifetime.end.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !478
  switch i64 %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i [
    i64 0, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
    i64 1, label %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  ]

bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %17 = load i8, ptr %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 1, !alias.scope !479, !noalias !482, !noundef !7
  switch i8 %17, label %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i [
    i8 43, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
    i8 45, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  ]

bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %18 = load i8, ptr %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 1, !alias.scope !479, !noalias !482, !noundef !7
  %cond.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i8 %18, 43
  br i1 %cond.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %rest.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1
  %rest.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add i64 %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, -1
  %19 = icmp ult i64 %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 18
  br i1 %19, label %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader

bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader: ; preds = %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %digits.sroa.16.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.ph = phi i64 [ %rest.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %digits.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.ph = phi ptr [ %rest.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  br label %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %_50.sroa.6.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ 0, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader ]
  %digits.sroa.16.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %rest.14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %digits.sroa.16.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.ph, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader ]
  %digits.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %rest.03.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %digits.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.ph, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader ]
  %_36.not.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %digits.sroa.16.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %_36.not.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %20 = icmp ult i64 %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 17
  br i1 %20, label %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.preheader

bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %digits.sroa.16.1.ph.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %x.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %rest.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %digits.sroa.0.1.ph.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %x.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb41.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %rest.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %_19.not51.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %digits.sroa.16.1.ph.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %_19.not51.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %rest.03.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %digits.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1
  %rest.14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add i64 %digits.sroa.16.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, -1
  %21 = call { i64, i1 } @llvm.umul.with.overflow.i64(i64 %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 10)
  %_72.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = extractvalue { i64, i1 } %21, 0
  %_45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i8, ptr %digits.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 1, !alias.scope !479, !noalias !482, !noundef !7
  %_44.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = zext i8 %_45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i32
  %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add nsw i32 %_44.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, -48
  %_16.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp ult i32 %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 10
  br i1 %_16.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %_72.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = extractvalue { i64, i1 } %21, 1
  br i1 %_72.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %x.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = zext nneg i32 %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i64
  %22 = call { i64, i1 } @llvm.uadd.with.overflow.i64(i64 %_72.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 %x.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i)
  %_75.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = extractvalue { i64, i1 } %22, 1
  %_76.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add nuw i64 %_72.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %x.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %_50.sroa.6.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = select i1 %_75.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 undef, i64 %_76.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, !prof !335
  br i1 %_75.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %digits.sroa.0.154.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %rest.09.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %digits.sroa.0.1.ph.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %digits.sroa.16.153.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %rest.110.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %digits.sroa.16.1.ph.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %result.sroa.0.152.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %24, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ 0, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %_26.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i8, ptr %digits.sroa.0.154.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 1, !alias.scope !479, !noalias !482, !noundef !7
  %_25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = zext i8 %_26.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i32
  %_14.i43.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add nsw i32 %_25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, -48
  %_16.i44.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp ult i32 %_14.i43.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 10
  br i1 %_16.i44.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %23 = mul i64 %result.sroa.0.152.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 10
  %rest.110.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add nsw i64 %digits.sroa.16.153.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, -1
  %rest.09.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %digits.sroa.0.154.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1
  %_30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = zext nneg i32 %_14.i43.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i64
  %24 = add i64 %23, %_30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %_19.not.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %rest.110.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %_19.not.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %_27.sroa.1710.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ undef, %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ undef, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ undef, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ 0, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %24, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ undef, %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %result.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %switch9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i1 [ false, %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ false, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ false, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ true, %bb13.preheader.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ true, %bb18.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %_16.i44.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ false, %bb25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ false, %bb23.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ false, %bb20.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %_36.not.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %25 = select i1 %switch9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 %_27.sroa.1710.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 2097152
  br label %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb8.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.end.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !478
  br label %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  %_0.sroa.0.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ 2097152, %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %25, %"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
; call <alloc::vec::Vec<T,A> as core::ops::drop::Drop>::drop
  call void @"_ZN70_$LT$alloc..vec..Vec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h7998dbaa770a4ab9E"(ptr noalias noundef nonnull align 8 dereferenceable(24) %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !470
; call <alloc::raw_vec::RawVec<T,A> as core::ops::drop::Drop>::drop
  call void @"_ZN77_$LT$alloc..raw_vec..RawVec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17ha2eeb185781bed7bE"(ptr noalias noundef nonnull align 8 dereferenceable(16) %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !470
  call void @llvm.lifetime.end.p0(i64 24, ptr nonnull %_14.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  call void @llvm.lifetime.end.p0(i64 24, ptr nonnull %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  br label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %amt.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ 2097152, %bb7.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %_0.sroa.0.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %val.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add i64 %amt.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 1
  store atomic i64 %val.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr @"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$3MIN17h87d33a8d78062a94E" monotonic, align 8, !noalias !470
  br label %bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %stack_size1.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %amt.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %16, %bb1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
; call std::thread::ThreadId::new
  %id.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = call noundef i64 @_ZN3std6thread8ThreadId3new17hc9d154472716b987E() #15, !noalias !470
  call void @llvm.lifetime.start.p0(i64 16, ptr nonnull %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
; call std::thread::Thread::new_unnamed
  %26 = call { i64, ptr } @_ZN3std6thread6Thread11new_unnamed17hd0cff894b06dc760E(i64 noundef %id.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !470
  %27 = extractvalue { i64, ptr } %26, 0
  %28 = extractvalue { i64, ptr } %26, 1
  store i64 %27, ptr %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  store ptr %28, ptr %10, align 8, !noalias !470
; call std::thread::spawnhook::run_spawn_hooks
  call void @_ZN3std6thread9spawnhook15run_spawn_hooks17hf3c302257b1eb886E(ptr noalias nocapture noundef nonnull sret([32 x i8]) align 8 dereferenceable(32) %hooks.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(16) %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !470
  call void @llvm.experimental.noalias.scope.decl(metadata !484)
  %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !alias.scope !484, !noalias !470, !noundef !7
  %trunc.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = trunc nuw i64 %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i1
  br i1 %trunc.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb2.i22.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i22.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %self4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %10, align 8, !alias.scope !484, !noalias !470, !nonnull !7, !noundef !7
  %29 = atomicrmw add ptr %self4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 monotonic, align 8, !noalias !487
  %_11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp slt i64 %29, 0
  br i1 %_11.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %bb2.i22.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.trap()
  unreachable

"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i22.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %_0.sroa.0.0.i21.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ 1, %bb2.i22.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ 0, %bb33.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ]
  %_0.sroa.3.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %10, align 8, !alias.scope !484, !noalias !470, !nonnull !7, !noundef !7
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  %30 = load volatile i8, ptr @__rust_no_alloc_shim_is_unstable, align 1, !noalias !488
  %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = call noalias noundef align 8 dereferenceable_or_null(48) ptr @__rust_alloc(i64 noundef 48, i64 noundef 8) #15, !noalias !488
  %31 = icmp eq ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, null
  br i1 %31, label %bb2.i24.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i24.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
; call alloc::alloc::handle_alloc_error
  call void @_ZN5alloc5alloc18handle_alloc_error17h350d9e939b3bb566E(i64 noundef 8, i64 noundef 48) #16, !noalias !488
  unreachable

_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  store i64 1, ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_57.sroa.4.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  store i64 1, ptr %_57.sroa.4.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_57.sroa.5.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  store ptr %_0.i.i.i.i.i.i.i, ptr %_57.sroa.5.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_57.sroa.6.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 24
  store i64 0, ptr %_57.sroa.6.0._0.i.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  store ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %32 = atomicrmw add ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 monotonic, align 8, !noalias !470
  %_70.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp slt i64 %32, 0
  br i1 %_70.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb39.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb40.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb40.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
; call std::thread::scoped::ScopeData::increment_num_running_threads
  call void @_ZN3std6thread6scoped9ScopeData29increment_num_running_threads17h48a82d80a58db262E(ptr noundef nonnull align 8 %_29.sroa.5.0._0.i.i.i.sroa_idx.i.i.i.i) #15, !noalias !470
  %33 = load volatile i8, ptr @__rust_no_alloc_shim_is_unstable, align 1, !noalias !491
  %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = call noalias noundef align 8 dereferenceable_or_null(72) ptr @__rust_alloc(i64 noundef 72, i64 noundef 8) #15, !noalias !491
  %34 = icmp eq ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, null
  br i1 %34, label %bb2.i27.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit28.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb39.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.trap()
  unreachable

bb2.i27.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb40.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
; call alloc::alloc::handle_alloc_error
  call void @_ZN5alloc5alloc18handle_alloc_error17h350d9e939b3bb566E(i64 noundef 8, i64 noundef 72) #16, !noalias !491
  unreachable

_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit28.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb40.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  store i64 %_0.sroa.0.0.i21.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_32.sroa.4.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  store ptr %_0.sroa.3.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %_32.sroa.4.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_32.sroa.5.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(32) %_32.sroa.5.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noundef nonnull align 8 dereferenceable(32) %hooks.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 32, i1 false), !noalias !470
  %_32.sroa.6.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 48
  store ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %_32.sroa.6.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_32.sroa.7.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 56
  store ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %_32.sroa.7.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
  %_32.sroa.8.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 64
  store ptr %state.i.i.i, ptr %_32.sroa.8.0._0.i.i.i25.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !470
; call std::sys::pal::unix::thread::Thread::new
  %35 = call { i64, ptr } @_ZN3std3sys3pal4unix6thread6Thread3new17hcf86c10dbfecd4f8E(i64 noundef %stack_size1.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noundef nonnull align 1 %_0.i.i.i25.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(32) @vtable.2) #15, !noalias !470
  %36 = extractvalue { i64, ptr } %35, 0
  %37 = extractvalue { i64, ptr } %35, 1
  %switch19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %36, 0
  br i1 %switch19.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit28.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %38 = ptrtoint ptr %37 to i64
  %_42.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !noalias !470, !noundef !7
  %_42.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %10, align 8, !noalias !470, !noundef !7
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  call void @llvm.lifetime.end.p0(i64 16, ptr nonnull %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  br label %_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %_ZN5alloc5alloc15exchange_malloc17hf398045ebdd4cdafE.exit28.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %39 = atomicrmw sub ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !494
  %40 = icmp eq i64 %39, 1
  br i1 %40, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !470
  br label %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb45.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %my_packet.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  call void @llvm.experimental.noalias.scope.decl(metadata !499)
  call void @llvm.experimental.noalias.scope.decl(metadata !502)
  %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !alias.scope !505, !noalias !470, !noundef !7
  %41 = icmp eq i64 %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %41, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb2.i.i30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i.i30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.experimental.noalias.scope.decl(metadata !506)
  call void @llvm.experimental.noalias.scope.decl(metadata !509)
  call void @llvm.experimental.noalias.scope.decl(metadata !512)
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %10, align 8, !alias.scope !515, !noalias !470, !nonnull !7, !noundef !7
  %42 = atomicrmw sub ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !516
  %43 = icmp eq i64 %42, 1
  br i1 %43, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb2.i.i30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %10) #15, !noalias !470
  br label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb2.i.i30.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.lifetime.end.p0(i64 16, ptr nonnull %my_thread.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !470
  br label %_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", %bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %self1.sroa.12.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %38, %bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ undef, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %self1.sroa.6.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %_42.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ %37, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %self1.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi i64 [ %_42.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb46.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i ], [ 2, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  call void @llvm.lifetime.end.p0(i64 32, ptr nonnull %hooks.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !456
  %44 = icmp eq i64 %self1.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 2
  br i1 %44, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:      ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.trap()
  unreachable

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:      ; preds = %_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !517
  store ptr %self1.sroa.6.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !517
; call core::result::unwrap_failed
  call void @_ZN4core6result13unwrap_failed17h99f0d0a1370fd0a2E(ptr noalias noundef nonnull readonly align 1 @alloc_e3605bf48dd8479a638909176cc37fce, i64 noundef 22, ptr noundef nonnull align 1 %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(32) @vtable.5, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_18e082cf62d71221ada67ee961331bd9) #16, !noalias !517
  unreachable

"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %self2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds %"core::mem::maybe_uninit::MaybeUninit<std::thread::scoped::ScopedJoinHandle<'_, u32>>", ptr %array.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 %guard.sroa.6.05.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  store i64 %self1.sroa.0.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !442, !noalias !521
  %item.sroa.2.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  store ptr %self1.sroa.6.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %item.sroa.2.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !442, !noalias !521
  %item.sroa.3.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  store ptr %_0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %item.sroa.3.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !442, !noalias !521
  %item.sroa.4.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 24
  store i64 %self1.sroa.12.0.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %item.sroa.4.0.self2.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !442, !noalias !521
  %_5.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = add nuw nsw i64 %guard.sroa.6.05.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 1
  %_4.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %guard.sroa.6.05.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %_4.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E.exit.i.i.i.i.i.i.i.i"

"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E.exit.i.i.i.i.i.i.i.i": ; preds = %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(64) %_3.i.i.i.i.i.i.i.i, ptr noundef nonnull align 8 dereferenceable(64) %array.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 64, i1 false), !noalias !524
  call void @llvm.lifetime.end.p0(i64 64, ptr nonnull %array.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !419
  %45 = getelementptr inbounds i8, ptr %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 24
  %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 16
  %46 = getelementptr inbounds i8, ptr %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %_13.i.i.i.i.i.i.i.i.i1.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %_3.i.i.i.i.i.i.i.i, i64 32
  call void @llvm.lifetime.start.p0(i64 32, ptr nonnull %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !525
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(32) %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noundef nonnull readonly align 8 dereferenceable(32) %_3.i.i.i.i.i.i.i.i, i64 32, i1 false), !noalias !543
  call void @llvm.experimental.noalias.scope.decl(metadata !544)
  %_3.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %45, align 8, !alias.scope !544, !noalias !547, !noundef !7
; call std::sys::pal::unix::thread::Thread::join
  call void @_ZN3std3sys3pal4unix6thread6Thread4join17hd1587248dc7758dfE(i64 noundef %_3.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !549
  call void @llvm.experimental.noalias.scope.decl(metadata !550)
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !553, !noalias !547, !nonnull !7, !noundef !7
  %_15.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %47 = cmpxchg ptr %_15.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1, i64 -1 acquire monotonic, align 8, !noalias !554
  %48 = extractvalue { i64, i1 } %47, 1
  br i1 %48, label %bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:    ; preds = %"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E.exit.i.i.i.i.i.i.i.i"
  %49 = load atomic i64, ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i acquire, align 8, !noalias !554
  %unique.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %49, 1
  store atomic i64 1, ptr %_15.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i release, align 8, !noalias !554
  br i1 %unique.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, !prof !555

bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:     ; preds = %bb4.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i", %bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E.exit.i.i.i.i.i.i.i.i"
; call core::option::unwrap_failed
  call void @_ZN4core6option13unwrap_failed17hae81b77f5ebcf619E(ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_000348c7bf3f12b3da1e8bf0607bfe87) #16, !noalias !549
  unreachable

bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:      ; preds = %bb4.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %self2.i.i.i.i.i.i.i.i.i.i.i.i2.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !544, !noalias !547, !nonnull !7, !noundef !7
  %50 = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i2.i.i.i.i.i.i.i.i, i64 24
  %result.sroa.0.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %50, align 8, !noalias !549
  store i64 0, ptr %50, align 8, !noalias !549
  %switch.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %result.sroa.0.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %switch.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb12.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb12.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:     ; preds = %bb9.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
; call core::option::unwrap_failed
  call void @_ZN4core6option13unwrap_failed17hae81b77f5ebcf619E(ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_d7ef66017a32d22abe5fd86be4298d90) #16, !noalias !549
  unreachable

bb13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i:     ; preds = %bb9.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %result.sroa.4.0..sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i2.i.i.i.i.i.i.i.i, i64 32
  %_3.sroa.0.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %result.sroa.4.0..sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !556
  %_3.sroa.5.0.result.sroa.4.0..sroa_idx.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.i.i.i.i.i.i2.i.i.i.i.i.i.i.i, i64 40
  %_3.sroa.5.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %_3.sroa.5.0.result.sroa.4.0..sroa_idx.i.i.sroa_idx.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !556
  call void @llvm.experimental.noalias.scope.decl(metadata !557)
  call void @llvm.experimental.noalias.scope.decl(metadata !560)
  %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i3.i.i.i.i.i.i.i.i = load i64, ptr %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !alias.scope !563, !noalias !547, !noundef !7
  %51 = icmp eq i64 %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i3.i.i.i.i.i.i.i.i, 0
  br i1 %51, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i4.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i4.i.i.i.i.i.i.i.i: ; preds = %bb13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.experimental.noalias.scope.decl(metadata !564)
  call void @llvm.experimental.noalias.scope.decl(metadata !567)
  call void @llvm.experimental.noalias.scope.decl(metadata !570)
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %46, align 8, !alias.scope !573, !noalias !547, !nonnull !7, !noundef !7
  %52 = atomicrmw sub ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !574
  %53 = icmp eq i64 %52, 1
  br i1 %53, label %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i4.i.i.i.i.i.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %46) #15, !noalias !547
  br label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i.i.i.i.i.i.i4.i.i.i.i.i.i.i.i, %bb13.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.experimental.noalias.scope.decl(metadata !575)
  call void @llvm.experimental.noalias.scope.decl(metadata !578)
  %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i5.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !581, !noalias !547, !nonnull !7, !noundef !7
  %54 = atomicrmw sub ptr %self1.i.i.i.i.i.i.i.i.i.i.i.i.i.i5.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !582
  %55 = icmp eq i64 %54, 1
  br i1 %55, label %bb2.i.i6.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i6.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !547
  br label %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i6.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.lifetime.end.p0(i64 32, ptr nonnull %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !525
  %56 = icmp eq ptr %_3.sroa.0.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, null
  br i1 %56, label %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb2.i.i.i.i.i1.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i1.i.i.i.i.i.i.i.i.i.i.i.i.i.i:       ; preds = %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i", %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  %_3.sroa.0.0.copyload.i.i.i.i.lcssa.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %_3.sroa.0.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ], [ %_3.sroa.0.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  %_3.sroa.5.0.copyload.i.i.i.i.lcssa.i.i.i.i.i.i.i.i.i.i.i.i.i.i = phi ptr [ %_3.sroa.5.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ], [ %_3.sroa.5.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i" ]
  call void @llvm.lifetime.start.p0(i64 16, ptr nonnull %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !583
  %57 = icmp ne ptr %_3.sroa.5.0.copyload.i.i.i.i.lcssa.i.i.i.i.i.i.i.i.i.i.i.i.i.i, null
  call void @llvm.assume(i1 %57)
  store ptr %_3.sroa.0.0.copyload.i.i.i.i.lcssa.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !583
  %58 = getelementptr inbounds i8, ptr %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  store ptr %_3.sroa.5.0.copyload.i.i.i.i.lcssa.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr %58, align 8, !noalias !583
; call core::result::unwrap_failed
  call void @_ZN4core6result13unwrap_failed17h99f0d0a1370fd0a2E(ptr noalias noundef nonnull readonly align 1 @alloc_00ae4b301f7fab8ac9617c03fcbd7274, i64 noundef 43, ptr noundef nonnull align 1 %e.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(32) @vtable.6, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_683fddd573f0b6281078b3fe8ef9f5d1) #16, !noalias !583
  unreachable

"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.lifetime.start.p0(i64 32, ptr nonnull %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !525
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(32) %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, ptr noundef nonnull readonly align 8 dereferenceable(32) %_13.i.i.i.i.i.i.i.i.i1.i.i.i.i.i.i.i.i, i64 32, i1 false), !noalias !543
  call void @llvm.experimental.noalias.scope.decl(metadata !586)
  %_3.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %45, align 8, !alias.scope !586, !noalias !547, !noundef !7
; call std::sys::pal::unix::thread::Thread::join
  call void @_ZN3std3sys3pal4unix6thread6Thread4join17hd1587248dc7758dfE(i64 noundef %_3.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !588
  call void @llvm.experimental.noalias.scope.decl(metadata !589)
  %self1.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !591, !noalias !547, !nonnull !7, !noundef !7
  %_15.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self1.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 8
  %59 = cmpxchg ptr %_15.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1, i64 -1 acquire monotonic, align 8, !noalias !592
  %60 = extractvalue { i64, i1 } %59, 1
  br i1 %60, label %bb4.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb4.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i:  ; preds = %"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E.exit.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  %61 = load atomic i64, ptr %self1.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i acquire, align 8, !noalias !592
  %unique.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %61, 1
  store atomic i64 1, ptr %_15.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i release, align 8, !noalias !592
  br i1 %unique.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb9.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb10.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, !prof !555

bb9.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i:    ; preds = %bb4.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %self2.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !586, !noalias !547, !nonnull !7, !noundef !7
  %62 = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 24
  %result.sroa.0.0.copyload.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %62, align 8, !noalias !588
  store i64 0, ptr %62, align 8, !noalias !588
  %switch.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = icmp eq i64 %result.sroa.0.0.copyload.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %switch.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb12.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %bb13.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb13.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i:   ; preds = %bb9.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  %result.sroa.4.0..sroa_idx.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 32
  %_3.sroa.0.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %result.sroa.4.0..sroa_idx.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !593
  %_3.sroa.5.0.result.sroa.4.0..sroa_idx.i.i.sroa_idx.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = getelementptr inbounds i8, ptr %self2.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 40
  %_3.sroa.5.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %_3.sroa.5.0.result.sroa.4.0..sroa_idx.i.i.sroa_idx.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !noalias !593
  call void @llvm.experimental.noalias.scope.decl(metadata !594)
  call void @llvm.experimental.noalias.scope.decl(metadata !596)
  %_2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load i64, ptr %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !range !51, !alias.scope !598, !noalias !547, !noundef !7
  %63 = icmp eq i64 %_2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, 0
  br i1 %63, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i", label %bb2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i

bb2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb13.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.experimental.noalias.scope.decl(metadata !599)
  call void @llvm.experimental.noalias.scope.decl(metadata !601)
  call void @llvm.experimental.noalias.scope.decl(metadata !603)
  %self1.i.i.i.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %46, align 8, !alias.scope !605, !noalias !547, !nonnull !7, !noundef !7
  %64 = atomicrmw sub ptr %self1.i.i.i.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !606
  %65 = icmp eq i64 %64, 1
  br i1 %65, label %bb2.i.i.i.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i.i.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %bb2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef nonnull align 8 dereferenceable(8) %46) #15, !noalias !547
  br label %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i.i.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb2.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %bb13.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i
  call void @llvm.experimental.noalias.scope.decl(metadata !607)
  call void @llvm.experimental.noalias.scope.decl(metadata !609)
  %self1.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i = load ptr, ptr %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i, align 8, !alias.scope !611, !noalias !547, !nonnull !7, !noundef !7
  %66 = atomicrmw sub ptr %self1.i.i.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, i64 1 release, align 8, !noalias !612
  %67 = icmp eq i64 %66, 1
  br i1 %67, label %bb2.i.i6.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, label %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

bb2.i.i6.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i: ; preds = %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hb4ac0130aeb6e027E"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %this.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i) #15, !noalias !547
  br label %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"

"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i": ; preds = %bb2.i.i6.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, %"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E.exit.i.i.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.lifetime.end.p0(i64 32, ptr nonnull %_2.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i), !noalias !525
  %68 = icmp eq ptr %_3.sroa.0.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i, null
  br i1 %68, label %_ZN3std9panicking3try7do_call17h7463885e37c362b8E.exit.i.i.i.i, label %bb2.i.i.i.i.i1.i.i.i.i.i.i.i.i.i.i.i.i.i.i

_ZN3std9panicking3try7do_call17h7463885e37c362b8E.exit.i.i.i.i: ; preds = %"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E.exit.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i"
  call void @llvm.lifetime.end.p0(i64 64, ptr nonnull %_3.i.i.i.i.i.i.i.i)
  %self13.i.i.i.i = load ptr, ptr %scope.i.i.i.i, align 8, !noalias !405, !nonnull !7, !noundef !7
  %_5714.i.i.i.i = getelementptr inbounds i8, ptr %self13.i.i.i.i, i64 32
  %69 = load atomic i64, ptr %_5714.i.i.i.i acquire, align 8, !noalias !405
  %70 = icmp eq i64 %69, 0
  br i1 %70, label %bb7.i.i.i.i, label %bb3.i.i.i.i

bb3.i.i.i.i:                                      ; preds = %_ZN3std9panicking3try7do_call17h7463885e37c362b8E.exit.i.i.i.i, %bb3.i.i.i.i
  %self8.i.i.i.i = load ptr, ptr %scope.i.i.i.i, align 8, !noalias !405, !nonnull !7, !noundef !7
  %_16.i.i.i.i = getelementptr inbounds i8, ptr %self8.i.i.i.i, i64 16
; call std::thread::Thread::park
  call void @_ZN3std6thread6Thread4park17h142431662fa8bf88E(ptr noalias noundef nonnull readonly align 8 dereferenceable(16) %_16.i.i.i.i) #15, !noalias !405
  %_57.i.i.i.i = getelementptr inbounds i8, ptr %self8.i.i.i.i, i64 32
  %71 = load atomic i64, ptr %_57.i.i.i.i acquire, align 8, !noalias !405
  %72 = icmp eq i64 %71, 0
  br i1 %72, label %bb7.i.i.i.i, label %bb3.i.i.i.i

bb7.i.i.i.i:                                      ; preds = %bb3.i.i.i.i, %_ZN3std9panicking3try7do_call17h7463885e37c362b8E.exit.i.i.i.i
  %self5.i.i.i.i = load ptr, ptr %scope.i.i.i.i, align 8, !noalias !405, !nonnull !7, !noundef !7
  %_69.i.i.i.i = getelementptr inbounds i8, ptr %self5.i.i.i.i, i64 40
  %73 = load atomic i8, ptr %_69.i.i.i.i monotonic, align 1, !noalias !405
  %74 = icmp eq i8 %73, 0
  br i1 %74, label %bb10.i.i.i.i, label %bb9.i.i.i.i, !prof !555

bb10.i.i.i.i:                                     ; preds = %bb7.i.i.i.i
  %75 = atomicrmw sub ptr %self5.i.i.i.i, i64 1 release, align 8, !noalias !613
  %76 = icmp eq i64 %75, 1
  br i1 %76, label %bb2.i.i.i.i.i.i.i, label %_ZN6litmus7outcome17hde798fe4fba0798aE.exit

bb2.i.i.i.i.i.i.i:                                ; preds = %bb10.i.i.i.i
  fence acquire
; call alloc::sync::Arc<T,A>::drop_slow
  call fastcc void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hc2c53821e748a6edE"(ptr noalias noundef nonnull readonly align 8 dereferenceable(8) %scope.i.i.i.i) #15, !noalias !405
  br label %_ZN6litmus7outcome17hde798fe4fba0798aE.exit

bb9.i.i.i.i:                                      ; preds = %bb7.i.i.i.i
  call void @llvm.lifetime.start.p0(i64 48, ptr nonnull %_24.i.i.i.i), !noalias !405
  store ptr @alloc_198df013c772c1ae8c70d4d658dd07e6, ptr %_24.i.i.i.i, align 8, !noalias !405
  %77 = getelementptr inbounds i8, ptr %_24.i.i.i.i, i64 8
  store i64 1, ptr %77, align 8, !noalias !405
  %78 = getelementptr inbounds i8, ptr %_24.i.i.i.i, i64 32
  store ptr null, ptr %78, align 8, !noalias !405
  %79 = getelementptr inbounds i8, ptr %_24.i.i.i.i, i64 16
  store ptr inttoptr (i64 8 to ptr), ptr %79, align 8, !noalias !405
  %80 = getelementptr inbounds i8, ptr %_24.i.i.i.i, i64 24
  store i64 0, ptr %80, align 8, !noalias !405
; call core::panicking::panic_fmt
  call void @_ZN4core9panicking9panic_fmt17h50cbc5603fabb2f5E(ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(48) %_24.i.i.i.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_46088c8da8e141bc413e151b584911e8) #16, !noalias !405
  unreachable

_ZN6litmus7outcome17hde798fe4fba0798aE.exit:      ; preds = %bb10.i.i.i.i, %bb2.i.i.i.i.i.i.i
  %81 = ptrtoint ptr %_3.sroa.5.0.copyload.i.i.i.i.1.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i64
  %82 = ptrtoint ptr %_3.sroa.5.0.copyload.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i.i to i64
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %scope.i.i.i.i), !noalias !405
  call void @llvm.lifetime.end.p0(i64 12, ptr nonnull %state.i.i.i), !noalias !396
  call void @llvm.lifetime.end.p0(i64 16, ptr nonnull %_4.i.i)
  %83 = and i64 %82, 4294967295
  %_9.i.i = icmp eq i64 %83, 0
  %84 = and i64 %81, 4294967295
  %85 = icmp eq i64 %84, 0
  %_0.sroa.0.0.i.i = select i1 %_9.i.i, i1 %85, i1 false
  br i1 %_0.sroa.0.0.i.i, label %bb2, label %bb4, !prof !335

bb4:                                              ; preds = %_ZN6litmus7outcome17hde798fe4fba0798aE.exit
  ret void

bb2:                                              ; preds = %_ZN6litmus7outcome17hde798fe4fba0798aE.exit
  call void @llvm.lifetime.start.p0(i64 48, ptr nonnull %_3)
  store ptr @alloc_1a98a5308a7d84d00c14c27c59a051e7, ptr %_3, align 8, !alias.scope !620
  %86 = getelementptr inbounds i8, ptr %_3, i64 8
  store i64 1, ptr %86, align 8, !alias.scope !620
  %87 = getelementptr inbounds i8, ptr %_3, i64 32
  store ptr null, ptr %87, align 8, !alias.scope !620
  %88 = getelementptr inbounds i8, ptr %_3, i64 16
  store ptr inttoptr (i64 8 to ptr), ptr %88, align 8, !alias.scope !620
  %89 = getelementptr inbounds i8, ptr %_3, i64 24
  store i64 0, ptr %89, align 8, !alias.scope !620
; call core::panicking::panic_fmt
  call void @_ZN4core9panicking9panic_fmt17h50cbc5603fabb2f5E(ptr noalias nocapture noundef nonnull readonly align 8 dereferenceable(48) %_3, ptr noalias noundef nonnull readonly align 8 dereferenceable(24) @alloc_cac45b9fd8119ece2ebe67bbbd140f16) #16
  unreachable
}

; core::slice::index::slice_start_index_len_fail
; Function Attrs: cold noinline noreturn nounwind nonlazybind
declare void @_ZN4core5slice5index26slice_start_index_len_fail17h26ddef9fe4f35a15E(i64 noundef, i64 noundef, ptr noalias noundef readonly align 8 dereferenceable(24)) unnamed_addr #4

; Function Attrs: mustprogress nocallback nofree nounwind willreturn memory(argmem: readwrite)
declare void @llvm.memcpy.p0.p0.i64(ptr noalias nocapture writeonly, ptr noalias nocapture readonly, i64, i1 immarg) #5

; Function Attrs: nounwind nonlazybind
declare noundef range(i32 0, 10) i32 @rust_eh_personality(i32 noundef, i32 noundef range(i32 1, 17), i64 noundef, ptr noundef, ptr noundef) unnamed_addr #0

; <std::sys::pal::unix::stdio::Stderr as std::io::Write>::write
; Function Attrs: nounwind nonlazybind
declare { i64, ptr } @"_ZN69_$LT$std..sys..pal..unix..stdio..Stderr$u20$as$u20$std..io..Write$GT$5write17h6921026c8f6e3aa7E"(ptr noalias noundef nonnull align 1, ptr noalias noundef nonnull readonly align 1, i64 noundef) unnamed_addr #0

; core::fmt::write
; Function Attrs: nounwind nonlazybind
declare noundef zeroext i1 @_ZN4core3fmt5write17h71df7391e8765678E(ptr noundef nonnull align 1, ptr noalias noundef readonly align 8 dereferenceable(48), ptr noalias nocapture noundef readonly align 8 dereferenceable(48)) unnamed_addr #0

; core::panicking::panic_fmt
; Function Attrs: cold noinline noreturn nounwind nonlazybind
declare void @_ZN4core9panicking9panic_fmt17h50cbc5603fabb2f5E(ptr noalias nocapture noundef readonly align 8 dereferenceable(48), ptr noalias noundef readonly align 8 dereferenceable(24)) unnamed_addr #4

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: write)
declare void @llvm.assume(i1 noundef) #6

; std::rt::lang_start_internal
; Function Attrs: nounwind nonlazybind
declare noundef i64 @_ZN3std2rt19lang_start_internal17h167576b9b374adf9E(ptr noundef nonnull align 1, ptr noalias noundef readonly align 8 dereferenceable(48), i64 noundef, ptr noundef, i8 noundef) unnamed_addr #0

; std::env::_var_os
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std3env7_var_os17hbb62050143b06de0E(ptr dead_on_unwind noalias nocapture noundef writable sret([24 x i8]) align 8 dereferenceable(24), ptr noalias noundef nonnull readonly align 1, i64 noundef) unnamed_addr #0

; std::sys::pal::unix::thread::Thread::join
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std3sys3pal4unix6thread6Thread4join17hd1587248dc7758dfE(i64 noundef) unnamed_addr #0

; core::option::unwrap_failed
; Function Attrs: cold noinline noreturn nounwind nonlazybind
declare void @_ZN4core6option13unwrap_failed17hae81b77f5ebcf619E(ptr noalias noundef readonly align 8 dereferenceable(24)) unnamed_addr #4

; Function Attrs: cold noreturn nounwind memory(inaccessiblemem: write)
declare void @llvm.trap() #7

; std::thread::current::current_or_unnamed
; Function Attrs: nounwind nonlazybind
declare { i64, ptr } @_ZN3std6thread7current18current_or_unnamed17hea1f6208806b3f33E() unnamed_addr #0

; std::thread::Thread::park
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std6thread6Thread4park17h142431662fa8bf88E(ptr noalias noundef readonly align 8 dereferenceable(16)) unnamed_addr #0

; std::thread::ThreadId::new
; Function Attrs: nounwind nonlazybind
declare noundef range(i64 1, 0) i64 @_ZN3std6thread8ThreadId3new17hc9d154472716b987E() unnamed_addr #0

; std::thread::Thread::new_unnamed
; Function Attrs: nounwind nonlazybind
declare { i64, ptr } @_ZN3std6thread6Thread11new_unnamed17hd0cff894b06dc760E(i64 noundef range(i64 1, 0)) unnamed_addr #0

; std::thread::spawnhook::run_spawn_hooks
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std6thread9spawnhook15run_spawn_hooks17hf3c302257b1eb886E(ptr dead_on_unwind noalias nocapture noundef writable sret([32 x i8]) align 8 dereferenceable(32), ptr noalias noundef readonly align 8 dereferenceable(16)) unnamed_addr #0

; std::thread::scoped::ScopeData::increment_num_running_threads
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std6thread6scoped9ScopeData29increment_num_running_threads17h48a82d80a58db262E(ptr noundef nonnull align 8) unnamed_addr #0

; std::sys::pal::unix::thread::Thread::new
; Function Attrs: nounwind nonlazybind
declare { i64, ptr } @_ZN3std3sys3pal4unix6thread6Thread3new17hcf86c10dbfecd4f8E(i64 noundef, ptr noundef nonnull align 1, ptr noalias noundef readonly align 8 dereferenceable(32)) unnamed_addr #0

; std::thread::current::set_current
; Function Attrs: nounwind nonlazybind
declare { i64, ptr } @_ZN3std6thread7current11set_current17h9525566106b8444bE(i64 noundef range(i64 0, 2), ptr noundef) unnamed_addr #0

; std::sys::pal::unix::abort_internal
; Function Attrs: noreturn nounwind nonlazybind
declare void @_ZN3std3sys3pal4unix14abort_internal17h7d7e9f64c74e1e05E() unnamed_addr #8

; std::thread::Thread::cname
; Function Attrs: nounwind nonlazybind
declare { ptr, i64 } @_ZN3std6thread6Thread5cname17h5a0e7f4b16c4c0dcE(ptr noalias noundef readonly align 8 dereferenceable(16)) unnamed_addr #0

; std::sys::pal::unix::thread::Thread::set_name
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std3sys3pal4unix6thread6Thread8set_name17h34adfecd3ae8c219E(ptr noalias noundef nonnull readonly align 1, i64 noundef) unnamed_addr #0

; std::sys::os_str::bytes::Slice::to_str
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std3sys6os_str5bytes5Slice6to_str17ha8ed898e7dac7d7aE(ptr dead_on_unwind noalias nocapture noundef writable sret([24 x i8]) align 8 dereferenceable(24), ptr noalias noundef nonnull readonly align 1, i64 noundef) unnamed_addr #0

; std::thread::spawnhook::ChildSpawnHooks::run
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std6thread9spawnhook15ChildSpawnHooks3run17h5786e327830f7c4fE(ptr noalias nocapture noundef align 8 dereferenceable(32)) unnamed_addr #0

; Function Attrs: mustprogress nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare { i64, i1 } @llvm.umul.with.overflow.i64(i64, i64) #9

; Function Attrs: mustprogress nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare { i64, i1 } @llvm.uadd.with.overflow.i64(i64, i64) #9

; <alloc::vec::Vec<T,A> as core::ops::drop::Drop>::drop
; Function Attrs: nounwind nonlazybind
declare void @"_ZN70_$LT$alloc..vec..Vec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h7998dbaa770a4ab9E"(ptr noalias noundef align 8 dereferenceable(24)) unnamed_addr #0

; <alloc::raw_vec::RawVec<T,A> as core::ops::drop::Drop>::drop
; Function Attrs: nounwind nonlazybind
declare void @"_ZN77_$LT$alloc..raw_vec..RawVec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17ha2eeb185781bed7bE"(ptr noalias noundef align 8 dereferenceable(16)) unnamed_addr #0

; <std::thread::spawnhook::SpawnHooks as core::ops::drop::Drop>::drop
; Function Attrs: nounwind nonlazybind
declare void @"_ZN76_$LT$std..thread..spawnhook..SpawnHooks$u20$as$u20$core..ops..drop..Drop$GT$4drop17h5bde410cd80307a3E"(ptr noalias noundef align 8 dereferenceable(8)) unnamed_addr #0

; <std::io::error::Error as core::fmt::Debug>::fmt
; Function Attrs: nounwind nonlazybind
declare noundef zeroext i1 @"_ZN58_$LT$std..io..error..Error$u20$as$u20$core..fmt..Debug$GT$3fmt17h4927fd0d5b57dfebE"(ptr noalias noundef readonly align 8 dereferenceable(8), ptr noalias noundef align 8 dereferenceable(64)) unnamed_addr #0

; core::result::unwrap_failed
; Function Attrs: cold noinline noreturn nounwind nonlazybind
declare void @_ZN4core6result13unwrap_failed17h99f0d0a1370fd0a2E(ptr noalias noundef nonnull readonly align 1, i64 noundef, ptr noundef nonnull align 1, ptr noalias noundef readonly align 8 dereferenceable(32), ptr noalias noundef readonly align 8 dereferenceable(24)) unnamed_addr #4

; alloc::alloc::handle_alloc_error
; Function Attrs: cold minsize noreturn nounwind nonlazybind optsize
declare void @_ZN5alloc5alloc18handle_alloc_error17h350d9e939b3bb566E(i64 noundef range(i64 1, -9223372036854775807), i64 noundef) unnamed_addr #10

; Function Attrs: nounwind nonlazybind allockind("alloc,uninitialized,aligned") allocsize(0)
declare noalias noundef ptr @__rust_alloc(i64 noundef, i64 allocalign noundef) unnamed_addr #11

; Function Attrs: nounwind nonlazybind allockind("free")
declare void @__rust_dealloc(ptr allocptr noundef, i64 noundef, i64 noundef) unnamed_addr #12

; <dyn core::any::Any+core::marker::Send as core::fmt::Debug>::fmt
; Function Attrs: nounwind nonlazybind
declare noundef zeroext i1 @"_ZN82_$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$u20$as$u20$core..fmt..Debug$GT$3fmt17hb5b619b3e3914e54E"(ptr noundef nonnull align 1, ptr noalias noundef readonly align 8 dereferenceable(32), ptr noalias noundef align 8 dereferenceable(64)) unnamed_addr #0

; std::thread::scoped::ScopeData::decrement_num_running_threads
; Function Attrs: nounwind nonlazybind
declare void @_ZN3std6thread6scoped9ScopeData29decrement_num_running_threads17hefd38726d9cd8ea6E(ptr noundef nonnull align 8, i1 noundef zeroext) unnamed_addr #0

; alloc::sync::Arc<T,A>::drop_slow
; Function Attrs: noinline nounwind nonlazybind
declare void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17h33613c92da8f755bE"(ptr noalias noundef align 8 dereferenceable(8)) unnamed_addr #2

; alloc::sync::Arc<T,A>::drop_slow
; Function Attrs: noinline nounwind nonlazybind
declare void @"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9drop_slow17hcab38468cc58a491E"(ptr noalias noundef align 8 dereferenceable(8)) unnamed_addr #2

; alloc::raw_vec::RawVecInner<A>::deallocate
; Function Attrs: nounwind nonlazybind
declare void @"_ZN5alloc7raw_vec20RawVecInner$LT$A$GT$10deallocate17h62ddace893d7abbbE"(ptr noalias noundef align 8 dereferenceable(16), i64 noundef range(i64 1, -9223372036854775807), i64 noundef) unnamed_addr #0

; Function Attrs: nounwind nonlazybind
define noundef i32 @main(i32 %0, ptr %1) unnamed_addr #0 {
top:
  %_8.i = alloca [8 x i8], align 8
  %2 = sext i32 %0 to i64
  call void @llvm.lifetime.start.p0(i64 8, ptr nonnull %_8.i)
  store ptr @_ZN6litmus4main17haee0c62ed6814ec0E, ptr %_8.i, align 8
; call std::rt::lang_start_internal
  %3 = call noundef i64 @_ZN3std2rt19lang_start_internal17h167576b9b374adf9E(ptr noundef nonnull align 1 %_8.i, ptr noalias noundef nonnull readonly align 8 dereferenceable(48) @vtable.1, i64 noundef %2, ptr noundef %1, i8 noundef 0) #15
  call void @llvm.lifetime.end.p0(i64 8, ptr nonnull %_8.i)
  %4 = trunc i64 %3 to i32
  ret i32 %4
}

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(i64 immarg, ptr nocapture) #13

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(i64 immarg, ptr nocapture) #13

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite)
declare void @llvm.experimental.noalias.scope.decl(metadata) #14

attributes #0 = { nounwind nonlazybind "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #1 = { inlinehint nounwind nonlazybind "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #2 = { noinline nounwind nonlazybind "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #3 = { inlinehint mustprogress nofree norecurse nounwind nonlazybind willreturn memory(argmem: readwrite) "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #4 = { cold noinline noreturn nounwind nonlazybind "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #5 = { mustprogress nocallback nofree nounwind willreturn memory(argmem: readwrite) }
attributes #6 = { mustprogress nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: write) }
attributes #7 = { cold noreturn nounwind memory(inaccessiblemem: write) }
attributes #8 = { noreturn nounwind nonlazybind "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #9 = { mustprogress nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #10 = { cold minsize noreturn nounwind nonlazybind optsize "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #11 = { nounwind nonlazybind allockind("alloc,uninitialized,aligned") allocsize(0) "alloc-family"="__rust_alloc" "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #12 = { nounwind nonlazybind allockind("free") "alloc-family"="__rust_alloc" "probe-stack"="inline-asm" "target-cpu"="x86-64" }
attributes #13 = { mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #14 = { nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite) }
attributes #15 = { nounwind }
attributes #16 = { noreturn nounwind }

!llvm.module.flags = !{!0, !1, !2}
!llvm.ident = !{!3}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 2, !"RtLibUseGOT", i32 1}
!3 = !{!"rustc version 1.85.0-nightly (5e1440ae5 2024-12-01)"}
!4 = !{!5}
!5 = distinct !{!5, !6, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E: %_1"}
!6 = distinct !{!6, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E"}
!7 = !{}
!8 = !{!9}
!9 = distinct !{!9, !10, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!10 = distinct !{!10, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!11 = !{!12}
!12 = distinct !{!12, !13, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!13 = distinct !{!13, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!14 = !{!12, !9}
!15 = !{!16, !18, !20, !22, !24, !5}
!16 = distinct !{!16, !17, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!17 = distinct !{!17, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!18 = distinct !{!18, !19, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!19 = distinct !{!19, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!20 = distinct !{!20, !21, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!21 = distinct !{!21, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!22 = distinct !{!22, !23, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!23 = distinct !{!23, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!24 = distinct !{!24, !25, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E: %_1"}
!25 = distinct !{!25, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"}
!26 = !{i64 8}
!27 = !{!12, !9, !16, !18, !20, !22, !24, !5}
!28 = !{!29}
!29 = distinct !{!29, !30, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!30 = distinct !{!30, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!31 = !{!29, !12, !9}
!32 = !{i64 0, i64 -9223372036854775808}
!33 = !{!29, !12, !9, !16, !18, !20, !22, !24, !5}
!34 = !{i64 1, i64 0}
!35 = !{!36, !16, !18, !20, !22, !24, !5}
!36 = distinct !{!36, !37, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!37 = distinct !{!37, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!38 = !{i32 4829832}
!39 = !{!40}
!40 = distinct !{!40, !41, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h48c4e8abe78e7c77E: %_1"}
!41 = distinct !{!41, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h48c4e8abe78e7c77E"}
!42 = !{!43}
!43 = distinct !{!43, !44, !"_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E: %dst.0"}
!44 = distinct !{!44, !"_ZN4core4char7methods15encode_utf8_raw17heabe8f25b2569415E"}
!45 = !{!46}
!46 = distinct !{!46, !47, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E: %_1"}
!47 = distinct !{!47, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$17h59e66f5b7961be72E"}
!48 = !{!49}
!49 = distinct !{!49, !50, !"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E: %self"}
!50 = distinct !{!50, !"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E"}
!51 = !{i64 0, i64 2}
!52 = !{!49, !46}
!53 = !{!54, !56}
!54 = distinct !{!54, !55, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h1d5149aaac1d8e94E: %_1"}
!55 = distinct !{!55, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h1d5149aaac1d8e94E"}
!56 = distinct !{!56, !57, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17ha023e47eebf7a998E: %self"}
!57 = distinct !{!57, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17ha023e47eebf7a998E"}
!58 = !{!59}
!59 = distinct !{!59, !60, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E: %_1"}
!60 = distinct !{!60, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E"}
!61 = !{!62}
!62 = distinct !{!62, !63, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E: %_1"}
!63 = distinct !{!63, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E"}
!64 = !{!62, !59}
!65 = !{!66}
!66 = distinct !{!66, !67, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E: %_1"}
!67 = distinct !{!67, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E"}
!68 = !{!66, !62, !59}
!69 = !{!70, !66, !62, !59}
!70 = distinct !{!70, !71, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E: %self"}
!71 = distinct !{!71, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E"}
!72 = !{!73, !75}
!73 = distinct !{!73, !74, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E: %self"}
!74 = distinct !{!74, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E"}
!75 = distinct !{!75, !76, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE: %_1"}
!76 = distinct !{!76, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE"}
!77 = !{!78}
!78 = distinct !{!78, !79, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1"}
!79 = distinct !{!79, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E"}
!80 = !{!81}
!81 = distinct !{!81, !82, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1"}
!82 = distinct !{!82, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E"}
!83 = !{!81, !78, !46}
!84 = !{!85}
!85 = distinct !{!85, !86, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1"}
!86 = distinct !{!86, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E"}
!87 = !{!88}
!88 = distinct !{!88, !89, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1"}
!89 = distinct !{!89, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E"}
!90 = !{!91}
!91 = distinct !{!91, !92, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self"}
!92 = distinct !{!92, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E"}
!93 = !{!91, !88, !85, !81, !78, !46}
!94 = !{!91, !88, !85, !81, !78}
!95 = !{!96}
!96 = distinct !{!96, !97, !"_ZN3std2rt10lang_start28_$u7b$$u7b$closure$u7d$$u7d$17ha8b8cae6bb6ded10E: %_1"}
!97 = distinct !{!97, !"_ZN3std2rt10lang_start28_$u7b$$u7b$closure$u7d$$u7d$17ha8b8cae6bb6ded10E"}
!98 = !{!99}
!99 = distinct !{!99, !100, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1"}
!100 = distinct !{!100, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E"}
!101 = !{!102}
!102 = distinct !{!102, !103, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1"}
!103 = distinct !{!103, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E"}
!104 = !{!102, !99}
!105 = !{!106}
!106 = distinct !{!106, !107, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1"}
!107 = distinct !{!107, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E"}
!108 = !{!109}
!109 = distinct !{!109, !110, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1"}
!110 = distinct !{!110, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E"}
!111 = !{!112}
!112 = distinct !{!112, !113, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self"}
!113 = distinct !{!113, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E"}
!114 = !{!112, !109, !106, !102, !99}
!115 = !{!116}
!116 = distinct !{!116, !117, !"_ZN4core3ptr106drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..spawnhook..SpawnHook$GT$$GT$$GT$17hcd9f30aa8911b9caE: %_1"}
!117 = distinct !{!117, !"_ZN4core3ptr106drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..spawnhook..SpawnHook$GT$$GT$$GT$17hcd9f30aa8911b9caE"}
!118 = !{!116, !119, !121}
!119 = distinct !{!119, !120, !"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E: %_1"}
!120 = distinct !{!120, !"_ZN4core3ptr55drop_in_place$LT$std..thread..spawnhook..SpawnHooks$GT$17h8f7fe6d295f4a9d3E"}
!121 = distinct !{!121, !122, !"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E: %_1"}
!122 = distinct !{!122, !"_ZN4core3ptr60drop_in_place$LT$std..thread..spawnhook..ChildSpawnHooks$GT$17h0268084a8f53e959E"}
!123 = !{!124, !126, !116}
!124 = distinct !{!124, !125, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h923a52a795456afaE: %self"}
!125 = distinct !{!125, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h923a52a795456afaE"}
!126 = distinct !{!126, !127, !"_ZN4core3ptr78drop_in_place$LT$alloc..sync..Arc$LT$std..thread..spawnhook..SpawnHook$GT$$GT$17heb922a6c4912bf5fE: %_1"}
!127 = distinct !{!127, !"_ZN4core3ptr78drop_in_place$LT$alloc..sync..Arc$LT$std..thread..spawnhook..SpawnHook$GT$$GT$17heb922a6c4912bf5fE"}
!128 = !{!129}
!129 = distinct !{!129, !130, !"_ZN4core3ptr177drop_in_place$LT$alloc..vec..Vec$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$$GT$17he30f3f704ccec0beE: %_1"}
!130 = distinct !{!130, !"_ZN4core3ptr177drop_in_place$LT$alloc..vec..Vec$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$$GT$17he30f3f704ccec0beE"}
!131 = !{!132}
!132 = distinct !{!132, !133, !"_ZN70_$LT$alloc..vec..Vec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h4f13dde857e5b817E: %self"}
!133 = distinct !{!133, !"_ZN70_$LT$alloc..vec..Vec$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h4f13dde857e5b817E"}
!134 = !{!132, !129, !121}
!135 = !{!136}
!136 = distinct !{!136, !137, !"_ZN4core3ptr164drop_in_place$LT$$u5b$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$u5d$$GT$17h6971d96166ffcdcbE: %_1.0"}
!137 = distinct !{!137, !"_ZN4core3ptr164drop_in_place$LT$$u5b$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$u5d$$GT$17h6971d96166ffcdcbE"}
!138 = !{!139}
!139 = distinct !{!139, !140, !"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE: %_1"}
!140 = distinct !{!140, !"_ZN4core3ptr154drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$u2b$Output$u20$$u3d$$u20$$LP$$RP$$u2b$core..marker..Send$GT$$GT$17h1bbfebd2c7ba84edE"}
!141 = !{!139, !136}
!142 = !{!132, !129}
!143 = !{!139, !136, !132, !129}
!144 = !{!145}
!145 = distinct !{!145, !146, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h68786b7cf81dd4f6E: %self"}
!146 = distinct !{!146, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h68786b7cf81dd4f6E"}
!147 = !{!145, !139, !136}
!148 = !{!145, !139, !136, !132, !129}
!149 = !{!150}
!150 = distinct !{!150, !151, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE: %_1"}
!151 = distinct !{!151, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE"}
!152 = !{!153}
!153 = distinct !{!153, !154, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E: %self"}
!154 = distinct !{!154, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E"}
!155 = !{!153, !150}
!156 = !{!157}
!157 = distinct !{!157, !158, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!158 = distinct !{!158, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!159 = !{!160}
!160 = distinct !{!160, !161, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!161 = distinct !{!161, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!162 = !{!160, !157}
!163 = !{!164}
!164 = distinct !{!164, !165, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!165 = distinct !{!165, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!166 = !{!167}
!167 = distinct !{!167, !168, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!168 = distinct !{!168, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!169 = !{!167, !164}
!170 = !{!171, !173, !160, !157}
!171 = distinct !{!171, !172, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!172 = distinct !{!172, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!173 = distinct !{!173, !174, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!174 = distinct !{!174, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!175 = !{!167, !164, !171, !173, !160, !157}
!176 = !{!177}
!177 = distinct !{!177, !178, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!178 = distinct !{!178, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!179 = !{!177, !167, !164}
!180 = !{!177, !167, !164, !171, !173, !160, !157}
!181 = !{!182, !171, !173, !160, !157}
!182 = distinct !{!182, !183, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!183 = distinct !{!183, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!184 = !{!185}
!185 = distinct !{!185, !186, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!186 = distinct !{!186, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!187 = !{!188}
!188 = distinct !{!188, !189, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!189 = distinct !{!189, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!190 = !{!188, !185}
!191 = !{!192, !194, !196, !198, !200}
!192 = distinct !{!192, !193, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!193 = distinct !{!193, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!194 = distinct !{!194, !195, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!195 = distinct !{!195, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!196 = distinct !{!196, !197, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!197 = distinct !{!197, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!198 = distinct !{!198, !199, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!199 = distinct !{!199, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!200 = distinct !{!200, !201, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E: %_1"}
!201 = distinct !{!201, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"}
!202 = !{!188, !185, !192, !194, !196, !198, !200}
!203 = !{!204}
!204 = distinct !{!204, !205, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!205 = distinct !{!205, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!206 = !{!204, !188, !185}
!207 = !{!204, !188, !185, !192, !194, !196, !198, !200}
!208 = !{!209, !192, !194, !196, !198, !200}
!209 = distinct !{!209, !210, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!210 = distinct !{!210, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!211 = !{!212}
!212 = distinct !{!212, !213, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E: %self"}
!213 = distinct !{!213, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E"}
!214 = !{!215}
!215 = distinct !{!215, !216, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E: %_1"}
!216 = distinct !{!216, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E"}
!217 = !{!218}
!218 = distinct !{!218, !219, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!219 = distinct !{!219, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!220 = !{!221}
!221 = distinct !{!221, !222, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!222 = distinct !{!222, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!223 = !{!221, !218}
!224 = !{!225, !227, !229, !231, !233, !215}
!225 = distinct !{!225, !226, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!226 = distinct !{!226, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!227 = distinct !{!227, !228, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!228 = distinct !{!228, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!229 = distinct !{!229, !230, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!230 = distinct !{!230, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!231 = distinct !{!231, !232, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!232 = distinct !{!232, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!233 = distinct !{!233, !234, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E: %_1"}
!234 = distinct !{!234, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"}
!235 = !{!221, !218, !225, !227, !229, !231, !233, !215}
!236 = !{!237}
!237 = distinct !{!237, !238, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!238 = distinct !{!238, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!239 = !{!237, !221, !218}
!240 = !{!237, !221, !218, !225, !227, !229, !231, !233, !215}
!241 = !{!242, !225, !227, !229, !231, !233, !215}
!242 = distinct !{!242, !243, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!243 = distinct !{!243, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!244 = !{!245}
!245 = distinct !{!245, !246, !"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E: %_1"}
!246 = distinct !{!246, !"_ZN4core3ptr51drop_in_place$LT$std..thread..Packet$LT$u32$GT$$GT$17h7bc9b7990a4fdeb9E"}
!247 = !{!248}
!248 = distinct !{!248, !249, !"_ZN70_$LT$std..thread..Packet$LT$T$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hfb74ce1a871af256E: %self"}
!249 = distinct !{!249, !"_ZN70_$LT$std..thread..Packet$LT$T$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hfb74ce1a871af256E"}
!250 = !{!248, !245}
!251 = !{!252}
!252 = distinct !{!252, !253, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17hc9d4d3f355a15255E: %self"}
!253 = distinct !{!253, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17hc9d4d3f355a15255E"}
!254 = !{!255}
!255 = distinct !{!255, !256, !"_ZN4core3ops8function6FnOnce9call_once17he18153303d389aa1E: argument 0"}
!256 = distinct !{!256, !"_ZN4core3ops8function6FnOnce9call_once17he18153303d389aa1E"}
!257 = !{!258}
!258 = distinct !{!258, !259, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E: %_1"}
!259 = distinct !{!259, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E"}
!260 = !{!261}
!261 = distinct !{!261, !262, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E: %_1"}
!262 = distinct !{!262, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E"}
!263 = !{!264}
!264 = distinct !{!264, !265, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E: %_1"}
!265 = distinct !{!265, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E"}
!266 = !{!264, !261, !258, !255, !252, !248, !245}
!267 = !{!268}
!268 = distinct !{!268, !269, !"_ZN70_$LT$std..thread..Packet$LT$T$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop28_$u7b$$u7b$closure$u7d$$u7d$17h1150795afc85f822E: %_1"}
!269 = distinct !{!269, !"_ZN70_$LT$std..thread..Packet$LT$T$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop28_$u7b$$u7b$closure$u7d$$u7d$17h1150795afc85f822E"}
!270 = !{!264, !261, !258, !268, !255, !252, !248, !245}
!271 = !{!272, !264, !261, !258, !268, !255, !252, !248, !245}
!272 = distinct !{!272, !273, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E: %self"}
!273 = distinct !{!273, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E"}
!274 = !{!255, !252, !248, !245}
!275 = !{!276, !278, !280, !245}
!276 = distinct !{!276, !277, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h57d0d10c9babe5daE: %self"}
!277 = distinct !{!277, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h57d0d10c9babe5daE"}
!278 = distinct !{!278, !279, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$17h3eb272f563c42ec3E: %_1"}
!279 = distinct !{!279, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$17h3eb272f563c42ec3E"}
!280 = distinct !{!280, !281, !"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E: %_1"}
!281 = distinct !{!281, !"_ZN4core3ptr103drop_in_place$LT$core..option..Option$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$$GT$17hb9791c97c504a4a1E"}
!282 = !{!283}
!283 = distinct !{!283, !284, !"_ZN4core3ptr183drop_in_place$LT$core..cell..UnsafeCell$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$$GT$17h3e21b94f5cd960f5E: %_1"}
!284 = distinct !{!284, !"_ZN4core3ptr183drop_in_place$LT$core..cell..UnsafeCell$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$$GT$17h3e21b94f5cd960f5E"}
!285 = !{!286}
!286 = distinct !{!286, !287, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E: %_1"}
!287 = distinct !{!287, !"_ZN4core3ptr153drop_in_place$LT$core..option..Option$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$$GT$17h1d60d295e7c9d580E"}
!288 = !{!286, !283, !245}
!289 = !{!290}
!290 = distinct !{!290, !291, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E: %_1"}
!291 = distinct !{!291, !"_ZN4core3ptr125drop_in_place$LT$core..result..Result$LT$u32$C$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$$GT$17hd3425d8b543fc341E"}
!292 = !{!290, !286, !283, !245}
!293 = !{!294}
!294 = distinct !{!294, !295, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E: %_1"}
!295 = distinct !{!295, !"_ZN4core3ptr91drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..any..Any$u2b$core..marker..Send$GT$$GT$17hc9fee97a767bd5f1E"}
!296 = !{!294, !290, !286, !283, !245}
!297 = !{!298, !294, !290, !286, !283, !245}
!298 = distinct !{!298, !299, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E: %self"}
!299 = distinct !{!299, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h43987547b237ce80E"}
!300 = !{!301, !303}
!301 = distinct !{!301, !302, !"_ZN72_$LT$alloc..sync..Weak$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h4fbbb21384358f06E: %self"}
!302 = distinct !{!302, !"_ZN72_$LT$alloc..sync..Weak$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h4fbbb21384358f06E"}
!303 = distinct !{!303, !304, !"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE: %_1"}
!304 = distinct !{!304, !"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..Packet$LT$u32$GT$$C$$RF$alloc..alloc..Global$GT$$GT$17h2ceee26f74b60a9bE"}
!305 = !{!306}
!306 = distinct !{!306, !307, !"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E: %_1"}
!307 = distinct !{!307, !"_ZN4core3ptr51drop_in_place$LT$std..thread..scoped..ScopeData$GT$17heab0d588adae99b3E"}
!308 = !{!309}
!309 = distinct !{!309, !310, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1"}
!310 = distinct !{!310, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E"}
!311 = !{!312}
!312 = distinct !{!312, !313, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1"}
!313 = distinct !{!313, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E"}
!314 = !{!312, !309, !306}
!315 = !{!316}
!316 = distinct !{!316, !317, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1"}
!317 = distinct !{!317, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E"}
!318 = !{!319}
!319 = distinct !{!319, !320, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1"}
!320 = distinct !{!320, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E"}
!321 = !{!322}
!322 = distinct !{!322, !323, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self"}
!323 = distinct !{!323, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E"}
!324 = !{!322, !319, !316, !312, !309, !306}
!325 = !{!326, !328}
!326 = distinct !{!326, !327, !"_ZN72_$LT$alloc..sync..Weak$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hd2740a3c670a3336E: %self"}
!327 = distinct !{!327, !"_ZN72_$LT$alloc..sync..Weak$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hd2740a3c670a3336E"}
!328 = distinct !{!328, !329, !"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E: %_1"}
!329 = distinct !{!329, !"_ZN4core3ptr103drop_in_place$LT$alloc..sync..Weak$LT$std..thread..scoped..ScopeData$C$$RF$alloc..alloc..Global$GT$$GT$17hcd060f8a017f0330E"}
!330 = !{i64 1}
!331 = !{i8 0, i8 42}
!332 = !{!333}
!333 = distinct !{!333, !334, !"_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E: %self"}
!334 = distinct !{!334, !"_ZN3std2io5error5Error14is_interrupted17hc4c94fd37f54e5c5E"}
!335 = !{!"branch_weights", !"expected", i32 1, i32 2000}
!336 = !{!337}
!337 = distinct !{!337, !338, !"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E: %slice.0"}
!338 = distinct !{!338, !"_ZN110_$LT$core..ops..range..RangeFrom$LT$usize$GT$$u20$as$u20$core..slice..index..SliceIndex$LT$$u5b$T$u5d$$GT$$GT$5index17h1ee9fd4792dfdc85E"}
!339 = !{!340}
!340 = distinct !{!340, !341, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!341 = distinct !{!341, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!342 = !{!343}
!343 = distinct !{!343, !344, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!344 = distinct !{!344, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!345 = !{!343, !340}
!346 = !{!347, !349, !351, !353, !355}
!347 = distinct !{!347, !348, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!348 = distinct !{!348, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!349 = distinct !{!349, !350, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!350 = distinct !{!350, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!351 = distinct !{!351, !352, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!352 = distinct !{!352, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!353 = distinct !{!353, !354, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!354 = distinct !{!354, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!355 = distinct !{!355, !356, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E: %_1"}
!356 = distinct !{!356, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"}
!357 = !{!343, !340, !347, !349, !351, !353, !355}
!358 = !{!359}
!359 = distinct !{!359, !360, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!360 = distinct !{!360, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!361 = !{!359, !343, !340}
!362 = !{!359, !343, !340, !347, !349, !351, !353, !355}
!363 = !{!364, !347, !349, !351, !353, !355}
!364 = distinct !{!364, !365, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!365 = distinct !{!365, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!366 = !{!367}
!367 = distinct !{!367, !368, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E: %_1"}
!368 = distinct !{!368, !"_ZN4core3ptr81drop_in_place$LT$core..result..Result$LT$$LP$$RP$$C$std..io..error..Error$GT$$GT$17hcb38a39298883f09E"}
!369 = !{!370}
!370 = distinct !{!370, !371, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E: %_1"}
!371 = distinct !{!371, !"_ZN4core3ptr43drop_in_place$LT$std..io..error..Custom$GT$17h3eaf63d85aa64f12E"}
!372 = !{!373}
!373 = distinct !{!373, !374, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE: %_1"}
!374 = distinct !{!374, !"_ZN4core3ptr118drop_in_place$LT$alloc..boxed..Box$LT$dyn$u20$core..error..Error$u2b$core..marker..Send$u2b$core..marker..Sync$GT$$GT$17h6cabc700c352d24bE"}
!375 = !{!373, !370}
!376 = !{!377, !379, !381, !383, !385, !367}
!377 = distinct !{!377, !378, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E: %_1"}
!378 = distinct !{!378, !"_ZN4core3ptr68drop_in_place$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$17hc80b03379b8feb37E"}
!379 = distinct !{!379, !380, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E: %_1"}
!380 = distinct !{!380, !"_ZN4core3ptr101drop_in_place$LT$std..io..error..ErrorData$LT$alloc..boxed..Box$LT$std..io..error..Custom$GT$$GT$$GT$17h0064e68945385cf4E"}
!381 = distinct !{!381, !382, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE: %self"}
!382 = distinct !{!382, !"_ZN78_$LT$std..io..error..repr_bitpacked..Repr$u20$as$u20$core..ops..drop..Drop$GT$4drop17hcdc7f8d366d27d4dE"}
!383 = distinct !{!383, !384, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE: %_1"}
!384 = distinct !{!384, !"_ZN4core3ptr57drop_in_place$LT$std..io..error..repr_bitpacked..Repr$GT$17h1571b96e04f2789aE"}
!385 = distinct !{!385, !386, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E: %_1"}
!386 = distinct !{!386, !"_ZN4core3ptr42drop_in_place$LT$std..io..error..Error$GT$17h1bb03561a51b81a0E"}
!387 = !{!373, !370, !377, !379, !381, !383, !385, !367}
!388 = !{!389}
!389 = distinct !{!389, !390, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE: %self"}
!390 = distinct !{!390, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h977adfe8e8d0ca9bE"}
!391 = !{!389, !373, !370}
!392 = !{!389, !373, !370, !377, !379, !381, !383, !385, !367}
!393 = !{!394, !377, !379, !381, !383, !385, !367}
!394 = distinct !{!394, !395, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE: %self"}
!395 = distinct !{!395, !"_ZN72_$LT$alloc..boxed..Box$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h582171b0bb9a0d3eE"}
!396 = !{!397}
!397 = distinct !{!397, !398, !"_ZN6litmus8parallel17h582bebe9afa5b4eeE: %workers"}
!398 = distinct !{!398, !"_ZN6litmus8parallel17h582bebe9afa5b4eeE"}
!399 = !{!400}
!400 = distinct !{!400, !401, !"_ZN6litmus5State3new17h6b32d615c0af45dfE: %_0"}
!401 = distinct !{!401, !"_ZN6litmus5State3new17h6b32d615c0af45dfE"}
!402 = !{!403}
!403 = distinct !{!403, !404, !"_ZN3std6thread6scoped5scope17hc7422139832927dcE: %f.0"}
!404 = distinct !{!404, !"_ZN3std6thread6scoped5scope17hc7422139832927dcE"}
!405 = !{!403, !406, !397}
!406 = distinct !{!406, !404, !"_ZN3std6thread6scoped5scope17hc7422139832927dcE: %f.1"}
!407 = !{!408, !403, !406, !397}
!408 = distinct !{!408, !409, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17h7b3fcb6066092986E: %x"}
!409 = distinct !{!409, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17h7b3fcb6066092986E"}
!410 = !{!411}
!411 = distinct !{!411, !412, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$17h3c492f7cd9787868E: %_1.0"}
!412 = distinct !{!412, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$17h3c492f7cd9787868E"}
!413 = !{!414}
!414 = distinct !{!414, !415, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E: %self"}
!415 = distinct !{!415, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E"}
!416 = !{!417}
!417 = distinct !{!417, !418, !"_ZN4core5array5drain16drain_array_with17hddb1a6fd5c99ff9eE: %array"}
!418 = distinct !{!418, !"_ZN4core5array5drain16drain_array_with17hddb1a6fd5c99ff9eE"}
!419 = !{!420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!420 = distinct !{!420, !421, !"_ZN4core5array11try_from_fn17hc12139508f3d0095E: %_0"}
!421 = distinct !{!421, !"_ZN4core5array11try_from_fn17hc12139508f3d0095E"}
!422 = distinct !{!422, !421, !"_ZN4core5array11try_from_fn17hc12139508f3d0095E: %cb"}
!423 = distinct !{!423, !424, !"_ZN4core5array25try_from_trusted_iterator17h2a0badca516fe080E: %_0"}
!424 = distinct !{!424, !"_ZN4core5array25try_from_trusted_iterator17h2a0badca516fe080E"}
!425 = distinct !{!425, !424, !"_ZN4core5array25try_from_trusted_iterator17h2a0badca516fe080E: %iter"}
!426 = distinct !{!426, !427, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$7try_map28_$u7b$$u7b$closure$u7d$$u7d$17hea5aea84a7e36383E: %_0"}
!427 = distinct !{!427, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$7try_map28_$u7b$$u7b$closure$u7d$$u7d$17hea5aea84a7e36383E"}
!428 = distinct !{!428, !427, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$7try_map28_$u7b$$u7b$closure$u7d$$u7d$17hea5aea84a7e36383E: %_1.0"}
!429 = distinct !{!429, !427, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$7try_map28_$u7b$$u7b$closure$u7d$$u7d$17hea5aea84a7e36383E: %_1.1"}
!430 = distinct !{!430, !418, !"_ZN4core5array5drain16drain_array_with17hddb1a6fd5c99ff9eE: %_0"}
!431 = distinct !{!431, !418, !"_ZN4core5array5drain16drain_array_with17hddb1a6fd5c99ff9eE: %func.0"}
!432 = distinct !{!432, !418, !"_ZN4core5array5drain16drain_array_with17hddb1a6fd5c99ff9eE: %func.1"}
!433 = distinct !{!433, !415, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E: %_0"}
!434 = distinct !{!434, !415, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E: %f.0"}
!435 = distinct !{!435, !415, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h5553748c6e0ec8e3E: %f.1"}
!436 = distinct !{!436, !412, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$17h3c492f7cd9787868E: %_1.1"}
!437 = distinct !{!437, !412, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$17h3c492f7cd9787868E: %scope"}
!438 = distinct !{!438, !439, !"_ZN3std6thread6scoped5scope28_$u7b$$u7b$closure$u7d$$u7d$17h9c46a12e78b3a946E: %_1"}
!439 = distinct !{!439, !"_ZN3std6thread6scoped5scope28_$u7b$$u7b$closure$u7d$$u7d$17h9c46a12e78b3a946E"}
!440 = distinct !{!440, !441, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17h812dc8d1063b2969E: %self"}
!441 = distinct !{!441, !"_ZN115_$LT$core..panic..unwind_safe..AssertUnwindSafe$LT$F$GT$$u20$as$u20$core..ops..function..FnOnce$LT$$LP$$RP$$GT$$GT$9call_once17h812dc8d1063b2969E"}
!442 = !{!443}
!443 = distinct !{!443, !444, !"_ZN4core5array18try_from_fn_erased17h708b7a00e1d22e64E: %buffer.0"}
!444 = distinct !{!444, !"_ZN4core5array18try_from_fn_erased17h708b7a00e1d22e64E"}
!445 = !{!417, !414, !411, !403, !397}
!446 = !{!447, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !431, !432, !433, !434, !435, !436, !437, !438, !440, !406}
!447 = distinct !{!447, !448, !"_ZN112_$LT$core..array..drain..Drain$LT$T$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17h843c6d5fe74fcb47E: %self"}
!448 = distinct !{!448, !"_ZN112_$LT$core..array..drain..Drain$LT$T$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17h843c6d5fe74fcb47E"}
!449 = distinct !{!449, !450, !"_ZN121_$LT$core..iter..adapters..map..Map$LT$I$C$F$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17h57b272f9edf8f39cE: %_0"}
!450 = distinct !{!450, !"_ZN121_$LT$core..iter..adapters..map..Map$LT$I$C$F$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17h57b272f9edf8f39cE"}
!451 = distinct !{!451, !450, !"_ZN121_$LT$core..iter..adapters..map..Map$LT$I$C$F$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17h57b272f9edf8f39cE: %self"}
!452 = distinct !{!452, !453, !"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E: %_0"}
!453 = distinct !{!453, !"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E"}
!454 = distinct !{!454, !453, !"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h895d8c64d73ec6b4E: %_1"}
!455 = distinct !{!455, !444, !"_ZN4core5array18try_from_fn_erased17h708b7a00e1d22e64E: %generator"}
!456 = !{!457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!457 = distinct !{!457, !458, !"_ZN3std6thread6scoped38_$LT$impl$u20$std..thread..Builder$GT$12spawn_scoped17h7de8d791b7fb2c58E: %_0"}
!458 = distinct !{!458, !"_ZN3std6thread6scoped38_$LT$impl$u20$std..thread..Builder$GT$12spawn_scoped17h7de8d791b7fb2c58E"}
!459 = distinct !{!459, !458, !"_ZN3std6thread6scoped38_$LT$impl$u20$std..thread..Builder$GT$12spawn_scoped17h7de8d791b7fb2c58E: %self"}
!460 = distinct !{!460, !458, !"_ZN3std6thread6scoped38_$LT$impl$u20$std..thread..Builder$GT$12spawn_scoped17h7de8d791b7fb2c58E: %scope"}
!461 = distinct !{!461, !462, !"_ZN3std6thread6scoped5Scope5spawn17hed72437b51c41e62E: %_0"}
!462 = distinct !{!462, !"_ZN3std6thread6scoped5Scope5spawn17hed72437b51c41e62E"}
!463 = distinct !{!463, !462, !"_ZN3std6thread6scoped5Scope5spawn17hed72437b51c41e62E: %self"}
!464 = distinct !{!464, !465, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h360cb55689a7e40eE: %_0"}
!465 = distinct !{!465, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h360cb55689a7e40eE"}
!466 = distinct !{!466, !465, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17h360cb55689a7e40eE: %_1"}
!467 = distinct !{!467, !468, !"_ZN4core3ops9try_trait26NeverShortCircuit$LT$T$GT$10wrap_mut_128_$u7b$$u7b$closure$u7d$$u7d$17hd65412f510fc904eE: %_0"}
!468 = distinct !{!468, !"_ZN4core3ops9try_trait26NeverShortCircuit$LT$T$GT$10wrap_mut_128_$u7b$$u7b$closure$u7d$$u7d$17hd65412f510fc904eE"}
!469 = distinct !{!469, !468, !"_ZN4core3ops9try_trait26NeverShortCircuit$LT$T$GT$10wrap_mut_128_$u7b$$u7b$closure$u7d$$u7d$17hd65412f510fc904eE: %_1"}
!470 = !{!471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!471 = distinct !{!471, !472, !"_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E: %_0"}
!472 = distinct !{!472, !"_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E"}
!473 = distinct !{!473, !472, !"_ZN3std6thread7Builder16spawn_unchecked_17h8af14e7eb0ea2077E: %self"}
!474 = !{i64 0, i64 -9223372036854775807}
!475 = !{!476}
!476 = distinct !{!476, !477, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE: %s"}
!477 = distinct !{!477, !"_ZN3std6thread7Builder16spawn_unchecked_28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha047660e1abb6f6fE"}
!478 = !{!476, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!479 = !{!480}
!480 = distinct !{!480, !481, !"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE: %src.0"}
!481 = distinct !{!481, !"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE"}
!482 = !{!483, !476, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!483 = distinct !{!483, !481, !"_ZN4core3num21_$LT$impl$u20$u64$GT$14from_str_radix17h90e6e32ae4b5830aE: %_0"}
!484 = !{!485}
!485 = distinct !{!485, !486, !"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E: %self"}
!486 = distinct !{!486, !"_ZN57_$LT$std..thread..Inner$u20$as$u20$core..clone..Clone$GT$5clone17h76e4c880899303e8E"}
!487 = !{!485, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!488 = !{!489, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!489 = distinct !{!489, !490, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17he5e55ef67cabf508E: %x"}
!490 = distinct !{!490, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17he5e55ef67cabf508E"}
!491 = !{!492, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!492 = distinct !{!492, !493, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17h5c9918815462162aE: %x"}
!493 = distinct !{!493, !"_ZN5alloc5boxed12Box$LT$T$GT$3new17h5c9918815462162aE"}
!494 = !{!495, !497, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!495 = distinct !{!495, !496, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E: %self"}
!496 = distinct !{!496, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E"}
!497 = distinct !{!497, !498, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE: %_1"}
!498 = distinct !{!498, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE"}
!499 = !{!500}
!500 = distinct !{!500, !501, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1"}
!501 = distinct !{!501, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E"}
!502 = !{!503}
!503 = distinct !{!503, !504, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1"}
!504 = distinct !{!504, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E"}
!505 = !{!503, !500}
!506 = !{!507}
!507 = distinct !{!507, !508, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1"}
!508 = distinct !{!508, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E"}
!509 = !{!510}
!510 = distinct !{!510, !511, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1"}
!511 = distinct !{!511, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E"}
!512 = !{!513}
!513 = distinct !{!513, !514, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self"}
!514 = distinct !{!514, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E"}
!515 = !{!513, !510, !507, !503, !500}
!516 = !{!513, !510, !507, !503, !500, !471, !473, !457, !459, !460, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!517 = !{!518, !520, !461, !463, !464, !466, !467, !469, !449, !451, !452, !454, !443, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!518 = distinct !{!518, !519, !"_ZN4core6result19Result$LT$T$C$E$GT$6expect17h2b43adb3d19dd077E: %t"}
!519 = distinct !{!519, !"_ZN4core6result19Result$LT$T$C$E$GT$6expect17h2b43adb3d19dd077E"}
!520 = distinct !{!520, !519, !"_ZN4core6result19Result$LT$T$C$E$GT$6expect17h2b43adb3d19dd077E: %self"}
!521 = !{!522, !455, !420, !422, !423, !425, !426, !428, !429, !430, !417, !431, !432, !433, !414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!522 = distinct !{!522, !523, !"_ZN4core5array14Guard$LT$T$GT$14push_unchecked17hb32586ca73d1fcd7E: %self"}
!523 = distinct !{!523, !"_ZN4core5array14Guard$LT$T$GT$14push_unchecked17hb32586ca73d1fcd7E"}
!524 = !{!414, !434, !435, !411, !436, !437, !438, !440, !403, !406, !397}
!525 = !{!526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!526 = distinct !{!526, !527, !"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E: %_0"}
!527 = distinct !{!527, !"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E"}
!528 = distinct !{!528, !527, !"_ZN3std6thread6scoped25ScopedJoinHandle$LT$T$GT$4join17hbd3e504f2f297b31E: %self"}
!529 = distinct !{!529, !530, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha19e0cc91799bd1bE: %handle"}
!530 = distinct !{!530, !"_ZN6litmus8parallel28_$u7b$$u7b$closure$u7d$$u7d$28_$u7b$$u7b$closure$u7d$$u7d$17ha19e0cc91799bd1bE"}
!531 = distinct !{!531, !532, !"_ZN4core3ops9try_trait26NeverShortCircuit$LT$T$GT$10wrap_mut_128_$u7b$$u7b$closure$u7d$$u7d$17hfb298f8b45efc44bE: %a"}
!532 = distinct !{!532, !"_ZN4core3ops9try_trait26NeverShortCircuit$LT$T$GT$10wrap_mut_128_$u7b$$u7b$closure$u7d$$u7d$17hfb298f8b45efc44bE"}
!533 = distinct !{!533, !534, !"_ZN121_$LT$core..iter..adapters..map..Map$LT$I$C$F$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17ha533bf7b8fbddfcdE: %self"}
!534 = distinct !{!534, !"_ZN121_$LT$core..iter..adapters..map..Map$LT$I$C$F$GT$$u20$as$u20$core..iter..traits..unchecked_iterator..UncheckedIterator$GT$14next_unchecked17ha533bf7b8fbddfcdE"}
!535 = distinct !{!535, !536, !"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E: %_1"}
!536 = distinct !{!536, !"_ZN4core5array25try_from_trusted_iterator4next28_$u7b$$u7b$closure$u7d$$u7d$17h7b5afa7eb45d9a82E"}
!537 = distinct !{!537, !538, !"_ZN4core5array18try_from_fn_erased17hcf0748c2362d413eE: %buffer.0"}
!538 = distinct !{!538, !"_ZN4core5array18try_from_fn_erased17hcf0748c2362d413eE"}
!539 = distinct !{!539, !540, !"_ZN4core5array5drain16drain_array_with17h511443e4c5aba559E: %array"}
!540 = distinct !{!540, !"_ZN4core5array5drain16drain_array_with17h511443e4c5aba559E"}
!541 = distinct !{!541, !542, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h64197a790bae75e1E: %self"}
!542 = distinct !{!542, !"_ZN4core5array40_$LT$impl$u20$$u5b$T$u3b$$u20$N$u5d$$GT$3map17h64197a790bae75e1E"}
!543 = !{!537, !411, !436, !437, !438, !440, !403, !406, !397}
!544 = !{!545}
!545 = distinct !{!545, !546, !"_ZN3std6thread18JoinInner$LT$T$GT$4join17h1ef61cc6956c99e9E: %self"}
!546 = distinct !{!546, !"_ZN3std6thread18JoinInner$LT$T$GT$4join17h1ef61cc6956c99e9E"}
!547 = !{!548, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!548 = distinct !{!548, !546, !"_ZN3std6thread18JoinInner$LT$T$GT$4join17h1ef61cc6956c99e9E: %val"}
!549 = !{!548, !545, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!550 = !{!551}
!551 = distinct !{!551, !552, !"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9is_unique17h6fbe901e679d6e47E: %self"}
!552 = distinct !{!552, !"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9is_unique17h6fbe901e679d6e47E"}
!553 = !{!551, !545}
!554 = !{!551, !548, !545, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!555 = !{!"branch_weights", !"expected", i32 2000, i32 1}
!556 = !{!545, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!557 = !{!558}
!558 = distinct !{!558, !559, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1"}
!559 = distinct !{!559, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E"}
!560 = !{!561}
!561 = distinct !{!561, !562, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1"}
!562 = distinct !{!562, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E"}
!563 = !{!561, !558, !545}
!564 = !{!565}
!565 = distinct !{!565, !566, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1"}
!566 = distinct !{!566, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E"}
!567 = !{!568}
!568 = distinct !{!568, !569, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1"}
!569 = distinct !{!569, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E"}
!570 = !{!571}
!571 = distinct !{!571, !572, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self"}
!572 = distinct !{!572, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E"}
!573 = !{!571, !568, !565, !561, !558, !545}
!574 = !{!571, !568, !565, !561, !558, !548, !545, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!575 = !{!576}
!576 = distinct !{!576, !577, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE: %_1"}
!577 = distinct !{!577, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE"}
!578 = !{!579}
!579 = distinct !{!579, !580, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E: %self"}
!580 = distinct !{!580, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E"}
!581 = !{!579, !576, !545}
!582 = !{!579, !576, !548, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!583 = !{!584, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!584 = distinct !{!584, !585, !"_ZN4core6result19Result$LT$T$C$E$GT$6unwrap17h4c42b1b4032f7d53E: %self"}
!585 = distinct !{!585, !"_ZN4core6result19Result$LT$T$C$E$GT$6unwrap17h4c42b1b4032f7d53E"}
!586 = !{!587}
!587 = distinct !{!587, !546, !"_ZN3std6thread18JoinInner$LT$T$GT$4join17h1ef61cc6956c99e9E: %self:It1"}
!588 = !{!548, !587, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!589 = !{!590}
!590 = distinct !{!590, !552, !"_ZN5alloc4sync16Arc$LT$T$C$A$GT$9is_unique17h6fbe901e679d6e47E: %self:It1"}
!591 = !{!590, !587}
!592 = !{!590, !548, !587, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!593 = !{!587, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!594 = !{!595}
!595 = distinct !{!595, !559, !"_ZN4core3ptr40drop_in_place$LT$std..thread..Thread$GT$17h75caab5493e80011E: %_1:It1"}
!596 = !{!597}
!597 = distinct !{!597, !562, !"_ZN4core3ptr39drop_in_place$LT$std..thread..Inner$GT$17hf9b355c4e22e7813E: %_1:It1"}
!598 = !{!597, !595, !587}
!599 = !{!600}
!600 = distinct !{!600, !566, !"_ZN4core3ptr90drop_in_place$LT$core..pin..Pin$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$$GT$17h495944acdec73442E: %_1:It1"}
!601 = !{!602}
!602 = distinct !{!602, !569, !"_ZN4core3ptr68drop_in_place$LT$alloc..sync..Arc$LT$std..thread..OtherInner$GT$$GT$17h1d4ac9e43b462d83E: %_1:It1"}
!603 = !{!604}
!604 = distinct !{!604, !572, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h96af8a9c2e1583c3E: %self:It1"}
!605 = !{!604, !602, !600, !597, !595, !587}
!606 = !{!604, !602, !600, !597, !595, !548, !587, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!607 = !{!608}
!608 = distinct !{!608, !577, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..Packet$LT$u32$GT$$GT$$GT$17hdd3032ed098054fbE: %_1:It1"}
!609 = !{!610}
!610 = distinct !{!610, !580, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17hae4dd693f67e5895E: %self:It1"}
!611 = !{!610, !608, !587}
!612 = !{!610, !608, !548, !526, !528, !529, !531, !533, !535, !537, !539, !541, !411, !436, !437, !438, !440, !403, !406, !397}
!613 = !{!614, !616, !618, !403, !406, !397}
!614 = distinct !{!614, !615, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h57d0d10c9babe5daE: %self"}
!615 = distinct !{!615, !"_ZN71_$LT$alloc..sync..Arc$LT$T$C$A$GT$$u20$as$u20$core..ops..drop..Drop$GT$4drop17h57d0d10c9babe5daE"}
!616 = distinct !{!616, !617, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$17h3eb272f563c42ec3E: %_1"}
!617 = distinct !{!617, !"_ZN4core3ptr75drop_in_place$LT$alloc..sync..Arc$LT$std..thread..scoped..ScopeData$GT$$GT$17h3eb272f563c42ec3E"}
!618 = distinct !{!618, !619, !"_ZN4core3ptr47drop_in_place$LT$std..thread..scoped..Scope$GT$17h407b7dbe094d8dfaE: %_1"}
!619 = distinct !{!619, !"_ZN4core3ptr47drop_in_place$LT$std..thread..scoped..Scope$GT$17h407b7dbe094d8dfaE"}
!620 = !{!621}
!621 = distinct !{!621, !622, !"_ZN4core3fmt9Arguments9new_const17h9e5c97104265563cE: %_0"}
!622 = distinct !{!622, !"_ZN4core3fmt9Arguments9new_const17h9e5c97104265563cE"}
