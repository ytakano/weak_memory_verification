; ModuleID = '/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/genmc-c/tmp/__genmc.ll.ebtUcg'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@x = internal global i32 0, align 4, !dbg !0
@.str = private unnamed_addr constant [25 x i8] c"success || expected != 0\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@errno = dso_local global i32 0, align 4, !dbg !28
@stdin = dso_local global ptr null, align 8, !dbg !32
@stdout = dso_local global ptr null, align 8, !dbg !37
@stderr = dso_local global ptr null, align 8, !dbg !39

; Function Attrs: noinline nounwind uwtable
define dso_local i32 @main() #0 !dbg !51 {
entry:
    #dbg_value(i32 0, !55, !DIExpression(), !56)
  %0 = cmpxchg weak ptr @x, i32 0, i32 1 monotonic monotonic, align 4, !dbg !57
  %1 = extractvalue { i32, i1 } %0, 0, !dbg !57
  %2 = extractvalue { i32, i1 } %0, 1, !dbg !57
  br i1 %2, label %cmpxchg.continue, label %cmpxchg.continue, !dbg !57

cmpxchg.continue:                                 ; preds = %entry, %entry
    #dbg_value(i32 %1, !55, !DIExpression(), !56)
    #dbg_value(i8 undef, !58, !DIExpression(), !56)
  br i1 %2, label %cond.end, label %lor.lhs.false, !dbg !60

lor.lhs.false:                                    ; preds = %cmpxchg.continue
  %cmp = icmp ne i32 %1, 0, !dbg !60
  br i1 %cmp, label %cond.end, label %cond.false, !dbg !60

cond.false:                                       ; preds = %lor.lhs.false
  call void @__VERIFIER_assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 136) #2, !dbg !60
  br label %cond.end, !dbg !60

cond.end:                                         ; preds = %cmpxchg.continue, %lor.lhs.false, %cond.false
  ret i32 0, !dbg !61
}

; Function Attrs: nounwind
declare void @__VERIFIER_assert_fail(ptr noundef, ptr noundef, i32 noundef) #1

; Function Attrs: nounwind
declare void @__VERIFIER_assume_internal(i1, i8) #2

; Function Attrs: nounwind
declare void @__VERIFIER_kill_thread(i1) #2

; Function Attrs: nounwind
declare i1 @__VERIFIER_opt_begin() #2

; Function Attrs: nounwind
declare void @__VERIFIER_loop_begin() #2

; Function Attrs: nounwind
declare void @__VERIFIER_spin_start() #2

; Function Attrs: nounwind
declare void @__VERIFIER_spin_end(i1) #2

; Function Attrs: nounwind
declare void @__VERIFIER_faiZNE_spin_end() #2

; Function Attrs: nounwind
declare void @__VERIFIER_lockZNE_spin_end() #2

attributes #0 = { noinline nounwind uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #2 = { nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!43, !44, !45, !46, !47, !48, !49}
!llvm.ident = !{!50}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !41, isLocal: true, isDefinition: true)
!2 = distinct !DICompileUnit(language: DW_LANG_C11, file: !3, producer: "Ubuntu clang version 19.1.1 (1ubuntu1~24.04.2)", isOptimized: false, runtimeVersion: 0, emissionKind: FullDebug, enums: !4, globals: !15, splitDebugInlining: false, nameTableKind: None)
!3 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/genmc-c", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!4 = !{!5}
!5 = !DICompositeType(tag: DW_TAG_enumeration_type, name: "memory_order", file: !6, line: 61, baseType: !7, size: 32, elements: !8)
!6 = !DIFile(filename: "genmc/lli/runtime-include/c/stdatomic.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "e0b50d9064c5b4d5d741a8c16fbfd08e")
!7 = !DIBasicType(name: "unsigned int", size: 32, encoding: DW_ATE_unsigned)
!8 = !{!9, !10, !11, !12, !13, !14}
!9 = !DIEnumerator(name: "memory_order_relaxed", value: 0)
!10 = !DIEnumerator(name: "memory_order_consume", value: 1)
!11 = !DIEnumerator(name: "memory_order_acquire", value: 2)
!12 = !DIEnumerator(name: "memory_order_release", value: 3)
!13 = !DIEnumerator(name: "memory_order_acq_rel", value: 4)
!14 = !DIEnumerator(name: "memory_order_seq_cst", value: 5)
!15 = !{!16, !23, !28, !32, !37, !39, !0}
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
!29 = distinct !DIGlobalVariable(name: "errno", scope: !2, file: !30, line: 126, type: !31, isLocal: false, isDefinition: true)
!30 = !DIFile(filename: "genmc/lli/runtime-include/c/errno.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "91e118040a3ab163aa96d3c3451866a3")
!31 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!32 = !DIGlobalVariableExpression(var: !33, expr: !DIExpression())
!33 = distinct !DIGlobalVariable(name: "stdin", scope: !2, file: !34, line: 15, type: !35, isLocal: false, isDefinition: true)
!34 = !DIFile(filename: "genmc/lli/runtime-include/c/stdio.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "0edd8f8afe87cbce24b4902f9dfb5d68")
!35 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !36, size: 64)
!36 = !DICompositeType(tag: DW_TAG_structure_type, name: "_IO_FILE", file: !34, line: 12, flags: DIFlagFwdDecl)
!37 = !DIGlobalVariableExpression(var: !38, expr: !DIExpression())
!38 = distinct !DIGlobalVariable(name: "stdout", scope: !2, file: !34, line: 16, type: !35, isLocal: false, isDefinition: true)
!39 = !DIGlobalVariableExpression(var: !40, expr: !DIExpression())
!40 = distinct !DIGlobalVariable(name: "stderr", scope: !2, file: !34, line: 17, type: !35, isLocal: false, isDefinition: true)
!41 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 97, baseType: !42)
!42 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !31)
!43 = !{i32 7, !"Dwarf Version", i32 5}
!44 = !{i32 2, !"Debug Info Version", i32 3}
!45 = !{i32 1, !"wchar_size", i32 4}
!46 = !{i32 8, !"PIC Level", i32 2}
!47 = !{i32 7, !"PIE Level", i32 2}
!48 = !{i32 7, !"uwtable", i32 2}
!49 = !{i32 7, !"frame-pointer", i32 2}
!50 = !{!"Ubuntu clang version 19.1.1 (1ubuntu1~24.04.2)"}
!51 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !52, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !54)
!52 = !DISubroutineType(types: !53)
!53 = !{!31}
!54 = !{}
!55 = !DILocalVariable(name: "expected", scope: !51, file: !18, line: 133, type: !31)
!56 = !DILocation(line: 0, scope: !51)
!57 = !DILocation(line: 134, column: 20, scope: !51)
!58 = !DILocalVariable(name: "success", scope: !51, file: !18, line: 134, type: !59)
!59 = !DIBasicType(name: "_Bool", size: 8, encoding: DW_ATE_boolean)
!60 = !DILocation(line: 136, column: 5, scope: !51)
!61 = !DILocation(line: 189, column: 5, scope: !51)
