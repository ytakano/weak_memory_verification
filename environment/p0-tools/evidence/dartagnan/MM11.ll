; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@x = internal global i32 0, align 4, !dbg !0
@.str = private unnamed_addr constant [25 x i8] c"success || expected != 0\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !45 {
entry:
  %retval = alloca i32, align 4
  %expected = alloca i32, align 4
  %success = alloca i8, align 1
  %.atomictmp = alloca i32, align 4
  %cmpxchg.bool = alloca i8, align 1
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %expected, metadata !49, metadata !DIExpression()), !dbg !50
  store i32 0, ptr %expected, align 4, !dbg !50
  call void @llvm.dbg.declare(metadata ptr %success, metadata !51, metadata !DIExpression()), !dbg !53
  store i32 1, ptr %.atomictmp, align 4, !dbg !54
  %0 = load i32, ptr %expected, align 4, !dbg !54
  %1 = load i32, ptr %.atomictmp, align 4, !dbg !54
  %2 = cmpxchg weak ptr @x, i32 %0, i32 %1 monotonic monotonic, align 4, !dbg !54
  %3 = extractvalue { i32, i1 } %2, 0, !dbg !54
  %4 = extractvalue { i32, i1 } %2, 1, !dbg !54
  br i1 %4, label %cmpxchg.continue, label %cmpxchg.store_expected, !dbg !54

cmpxchg.store_expected:                           ; preds = %entry
  store i32 %3, ptr %expected, align 4, !dbg !54
  br label %cmpxchg.continue, !dbg !54

cmpxchg.continue:                                 ; preds = %cmpxchg.store_expected, %entry
  %frombool = zext i1 %4 to i8, !dbg !54
  store i8 %frombool, ptr %cmpxchg.bool, align 1, !dbg !54
  %5 = load i8, ptr %cmpxchg.bool, align 1, !dbg !54
  %tobool = trunc i8 %5 to i1, !dbg !54
  %frombool1 = zext i1 %tobool to i8, !dbg !53
  store i8 %frombool1, ptr %success, align 1, !dbg !53
  %6 = load i8, ptr %success, align 1, !dbg !55
  %tobool2 = trunc i8 %6 to i1, !dbg !55
  br i1 %tobool2, label %cond.true, label %lor.lhs.false, !dbg !55

lor.lhs.false:                                    ; preds = %cmpxchg.continue
  %7 = load i32, ptr %expected, align 4, !dbg !55
  %cmp = icmp ne i32 %7, 0, !dbg !55
  br i1 %cmp, label %cond.true, label %cond.false, !dbg !55

cond.true:                                        ; preds = %lor.lhs.false, %cmpxchg.continue
  br label %cond.end, !dbg !55

cond.false:                                       ; preds = %lor.lhs.false
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 136, ptr noundef @__PRETTY_FUNCTION__.main) #3, !dbg !55
  unreachable, !dbg !55

8:                                                ; No predecessors!
  br label %cond.end, !dbg !55

cond.end:                                         ; preds = %8, %cond.true
  ret i32 0, !dbg !56
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

; Function Attrs: noreturn nounwind
declare void @__assert_fail(ptr noundef, ptr noundef, i32 noundef, ptr noundef) #2

attributes #0 = { noinline nounwind optnone uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #2 = { noreturn nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { noreturn nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!37, !38, !39, !40, !41, !42, !43}
!llvm.ident = !{!44}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !34, isLocal: true, isDefinition: true)
!2 = distinct !DICompileUnit(language: DW_LANG_C11, file: !3, producer: "Ubuntu clang version 18.1.3 (1ubuntu1)", isOptimized: false, runtimeVersion: 0, emissionKind: FullDebug, enums: !4, globals: !15, splitDebugInlining: false, nameTableKind: None)
!3 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/dartagnan", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!4 = !{!5}
!5 = !DICompositeType(tag: DW_TAG_enumeration_type, name: "memory_order", file: !6, line: 65, baseType: !7, size: 32, elements: !8)
!6 = !DIFile(filename: "/usr/lib/llvm-18/lib/clang/18/include/stdatomic.h", directory: "", checksumkind: CSK_MD5, checksum: "1c2aee2a953dfc5407753d1f439b6977")
!7 = !DIBasicType(name: "unsigned int", size: 32, encoding: DW_ATE_unsigned)
!8 = !{!9, !10, !11, !12, !13, !14}
!9 = !DIEnumerator(name: "memory_order_relaxed", value: 0)
!10 = !DIEnumerator(name: "memory_order_consume", value: 1)
!11 = !DIEnumerator(name: "memory_order_acquire", value: 2)
!12 = !DIEnumerator(name: "memory_order_release", value: 3)
!13 = !DIEnumerator(name: "memory_order_acq_rel", value: 4)
!14 = !DIEnumerator(name: "memory_order_seq_cst", value: 5)
!15 = !{!16, !23, !28, !0}
!16 = !DIGlobalVariableExpression(var: !17, expr: !DIExpression())
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 136, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 200, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 25)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 136, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 136, type: !30, isLocal: true, isDefinition: true)
!30 = !DICompositeType(tag: DW_TAG_array_type, baseType: !31, size: 120, elements: !32)
!31 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !20)
!32 = !{!33}
!33 = !DISubrange(count: 15)
!34 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 101, baseType: !35)
!35 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !36)
!36 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!37 = !{i32 7, !"Dwarf Version", i32 5}
!38 = !{i32 2, !"Debug Info Version", i32 3}
!39 = !{i32 1, !"wchar_size", i32 4}
!40 = !{i32 8, !"PIC Level", i32 2}
!41 = !{i32 7, !"PIE Level", i32 2}
!42 = !{i32 7, !"uwtable", i32 2}
!43 = !{i32 7, !"frame-pointer", i32 2}
!44 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!45 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !46, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !48)
!46 = !DISubroutineType(types: !47)
!47 = !{!36}
!48 = !{}
!49 = !DILocalVariable(name: "expected", scope: !45, file: !18, line: 133, type: !36)
!50 = !DILocation(line: 133, column: 9, scope: !45)
!51 = !DILocalVariable(name: "success", scope: !45, file: !18, line: 134, type: !52)
!52 = !DIBasicType(name: "_Bool", size: 8, encoding: DW_ATE_boolean)
!53 = !DILocation(line: 134, column: 10, scope: !45)
!54 = !DILocation(line: 134, column: 20, scope: !45)
!55 = !DILocation(line: 136, column: 5, scope: !45)
!56 = !DILocation(line: 189, column: 5, scope: !45)
