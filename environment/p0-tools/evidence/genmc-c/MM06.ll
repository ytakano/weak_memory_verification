; ModuleID = '/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/genmc-c/tmp/__genmc.ll.zrIYFE'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [15 x i8] c"result[0] != 1\00", align 1, !dbg !18
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !25
@errno = dso_local global i32 0, align 4, !dbg !30
@stdin = dso_local global ptr null, align 8, !dbg !34
@stdout = dso_local global ptr null, align 8, !dbg !39
@stderr = dso_local global ptr null, align 8, !dbg !41
@.str.2 = private unnamed_addr constant [51 x i8] c"Invalid argument in pthread_create(): NULL pointer\00", align 1, !dbg !43
@.str.3 = private unnamed_addr constant [80 x i8] c"__start_routine != NULL && \22Invalid argument in pthread_create(): NULL pointer\22\00", align 1, !dbg !49
@.str.4 = private unnamed_addr constant [73 x i8] c"/tmp/weak-memory-p0-tools.KU9CQUIn/genmc/lli/runtime-include/c/pthread.h\00", align 1, !dbg !54
@x = internal global i32 0, align 4, !dbg !59
@y = internal global i32 0, align 4, !dbg !63

; Function Attrs: noinline nounwind uwtable
define dso_local i32 @main() #0 !dbg !76 {
pthread_join.exit:
    #dbg_value(ptr undef, !80, !DIExpression(), !102)
    #dbg_value(ptr null, !104, !DIExpression(), !102)
    #dbg_value(ptr @publish, !105, !DIExpression(), !102)
    #dbg_value(ptr null, !106, !DIExpression(), !102)
  %call.i27 = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @publish, ptr noundef null) #3, !dbg !107
  %conv.i28 = sext i32 %call.i27 to i64, !dbg !107
    #dbg_value(i64 %conv.i28, !108, !DIExpression(DW_OP_LLVM_fragment, 0, 64), !110)
    #dbg_value(ptr undef, !80, !DIExpression(), !111)
    #dbg_value(ptr null, !104, !DIExpression(), !111)
    #dbg_value(ptr @observe, !105, !DIExpression(), !111)
    #dbg_value(ptr null, !106, !DIExpression(), !111)
  %call.i17 = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @observe, ptr noundef null) #3, !dbg !113
  %conv.i18 = sext i32 %call.i17 to i64, !dbg !113
    #dbg_value(i64 %conv.i18, !108, !DIExpression(DW_OP_LLVM_fragment, 64, 64), !110)
    #dbg_value(ptr undef, !80, !DIExpression(), !114)
    #dbg_value(ptr null, !104, !DIExpression(), !114)
    #dbg_value(ptr @extend, !105, !DIExpression(), !114)
    #dbg_value(ptr null, !106, !DIExpression(), !114)
  %call.i = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @extend, ptr noundef null) #3, !dbg !116
  %conv.i = sext i32 %call.i to i64, !dbg !116
    #dbg_value(i64 %conv.i, !108, !DIExpression(DW_OP_LLVM_fragment, 128, 64), !110)
    #dbg_value(i64 %conv.i28, !117, !DIExpression(), !122)
    #dbg_value(ptr null, !124, !DIExpression(), !122)
  %call.i43 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i28) #3, !dbg !125
    #dbg_value(ptr %call.i43, !126, !DIExpression(), !122)
    #dbg_value(i64 %conv.i18, !117, !DIExpression(), !127)
    #dbg_value(ptr null, !124, !DIExpression(), !127)
  %call.i36 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i18) #3, !dbg !129
    #dbg_value(ptr %call.i36, !126, !DIExpression(), !127)
    #dbg_value(i64 %conv.i, !117, !DIExpression(), !130)
    #dbg_value(ptr null, !124, !DIExpression(), !130)
  %call.i31 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i) #3, !dbg !132
    #dbg_value(ptr %call.i31, !126, !DIExpression(), !130)
  %0 = load i32, ptr @result, align 16, !dbg !133
  %cmp = icmp ne i32 %0, 1, !dbg !133
  br i1 %cmp, label %cond.end, label %cond.false, !dbg !133

cond.false:                                       ; preds = %pthread_join.exit
  call void @__VERIFIER_assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 186) #3, !dbg !133
  br label %cond.end, !dbg !133

cond.end:                                         ; preds = %pthread_join.exit, %cond.false
  ret i32 0, !dbg !134
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @publish(ptr %unused) #0 !dbg !135 {
entry:
    #dbg_value(ptr poison, !136, !DIExpression(), !137)
  store atomic i32 1, ptr @x monotonic, align 4, !dbg !138
  store atomic i32 1, ptr @y release, align 4, !dbg !139
  ret ptr null, !dbg !140
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @observe(ptr %unused) #0 !dbg !141 {
entry:
    #dbg_value(ptr poison, !142, !DIExpression(), !143)
  %0 = load atomic i32, ptr @y acquire, align 4, !dbg !144
    #dbg_value(i32 %0, !145, !DIExpression(), !143)
  %cmp = icmp eq i32 %0, 2, !dbg !146
    #dbg_value(i8 undef, !147, !DIExpression(), !143)
  br i1 %cmp, label %if.then, label %if.end, !dbg !149

if.then:                                          ; preds = %entry
  %1 = load atomic i32, ptr @x monotonic, align 4, !dbg !150
  %tobool = icmp ne i32 %1, 0, !dbg !150
  %cond = select i1 %tobool, i32 2, i32 1, !dbg !150
  store i32 %cond, ptr @result, align 16, !dbg !153
  br label %if.end, !dbg !154

if.end:                                           ; preds = %if.then, %entry
  ret ptr null, !dbg !155
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @extend(ptr %unused) #0 !dbg !156 {
entry:
    #dbg_value(ptr poison, !157, !DIExpression(), !158)
    #dbg_value(i32 1, !159, !DIExpression(), !158)
  %0 = cmpxchg ptr @y, i32 1, i32 2 monotonic monotonic, align 4, !dbg !160
  %1 = extractvalue { i32, i1 } %0, 1, !dbg !160
  br i1 %1, label %cmpxchg.continue, label %cmpxchg.continue, !dbg !160

cmpxchg.continue:                                 ; preds = %entry, %entry
  ret ptr null, !dbg !161
}

; Function Attrs: nounwind
declare void @__VERIFIER_assert_fail(ptr noundef, ptr noundef, i32 noundef) #1

; Function Attrs: nounwind
declare i32 @__VERIFIER_thread_create(ptr noundef, ptr noundef, ptr noundef) #1

; Function Attrs: nounwind
declare ptr @__VERIFIER_thread_join(i64 noundef) #1

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite)
declare void @llvm.experimental.noalias.scope.decl(metadata) #2

; Function Attrs: nounwind
declare void @__VERIFIER_assume_internal(i1, i8) #3

; Function Attrs: nounwind
declare void @__VERIFIER_kill_thread(i1) #3

; Function Attrs: nounwind
declare i1 @__VERIFIER_opt_begin() #3

; Function Attrs: nounwind
declare void @__VERIFIER_loop_begin() #3

; Function Attrs: nounwind
declare void @__VERIFIER_spin_start() #3

; Function Attrs: nounwind
declare void @__VERIFIER_spin_end(i1) #3

; Function Attrs: nounwind
declare void @__VERIFIER_faiZNE_spin_end() #3

; Function Attrs: nounwind
declare void @__VERIFIER_lockZNE_spin_end() #3

attributes #0 = { noinline nounwind uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #2 = { nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite) }
attributes #3 = { nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!68, !69, !70, !71, !72, !73, !74}
!llvm.ident = !{!75}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "result", scope: !2, file: !20, line: 12, type: !65, isLocal: true, isDefinition: true)
!2 = distinct !DICompileUnit(language: DW_LANG_C11, file: !3, producer: "Ubuntu clang version 19.1.1 (1ubuntu1~24.04.2)", isOptimized: false, runtimeVersion: 0, emissionKind: FullDebug, enums: !4, retainedTypes: !15, globals: !17, splitDebugInlining: false, nameTableKind: None)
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
!15 = !{!16}
!16 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: null, size: 64)
!17 = !{!18, !25, !30, !34, !39, !41, !0, !43, !49, !54, !59, !63}
!18 = !DIGlobalVariableExpression(var: !19, expr: !DIExpression())
!19 = distinct !DIGlobalVariable(scope: null, file: !20, line: 186, type: !21, isLocal: true, isDefinition: true)
!20 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!21 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 120, elements: !23)
!22 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!23 = !{!24}
!24 = !DISubrange(count: 15)
!25 = !DIGlobalVariableExpression(var: !26, expr: !DIExpression())
!26 = distinct !DIGlobalVariable(scope: null, file: !20, line: 186, type: !27, isLocal: true, isDefinition: true)
!27 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 688, elements: !28)
!28 = !{!29}
!29 = !DISubrange(count: 86)
!30 = !DIGlobalVariableExpression(var: !31, expr: !DIExpression())
!31 = distinct !DIGlobalVariable(name: "errno", scope: !2, file: !32, line: 126, type: !33, isLocal: false, isDefinition: true)
!32 = !DIFile(filename: "genmc/lli/runtime-include/c/errno.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "91e118040a3ab163aa96d3c3451866a3")
!33 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!34 = !DIGlobalVariableExpression(var: !35, expr: !DIExpression())
!35 = distinct !DIGlobalVariable(name: "stdin", scope: !2, file: !36, line: 15, type: !37, isLocal: false, isDefinition: true)
!36 = !DIFile(filename: "genmc/lli/runtime-include/c/stdio.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "0edd8f8afe87cbce24b4902f9dfb5d68")
!37 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !38, size: 64)
!38 = !DICompositeType(tag: DW_TAG_structure_type, name: "_IO_FILE", file: !36, line: 12, flags: DIFlagFwdDecl)
!39 = !DIGlobalVariableExpression(var: !40, expr: !DIExpression())
!40 = distinct !DIGlobalVariable(name: "stdout", scope: !2, file: !36, line: 16, type: !37, isLocal: false, isDefinition: true)
!41 = !DIGlobalVariableExpression(var: !42, expr: !DIExpression())
!42 = distinct !DIGlobalVariable(name: "stderr", scope: !2, file: !36, line: 17, type: !37, isLocal: false, isDefinition: true)
!43 = !DIGlobalVariableExpression(var: !44, expr: !DIExpression())
!44 = distinct !DIGlobalVariable(scope: null, file: !45, line: 145, type: !46, isLocal: true, isDefinition: true)
!45 = !DIFile(filename: "genmc/lli/runtime-include/c/pthread.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "319ef260bbe12ffd31074a993ca4fff4")
!46 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 408, elements: !47)
!47 = !{!48}
!48 = !DISubrange(count: 51)
!49 = !DIGlobalVariableExpression(var: !50, expr: !DIExpression())
!50 = distinct !DIGlobalVariable(scope: null, file: !45, line: 145, type: !51, isLocal: true, isDefinition: true)
!51 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 640, elements: !52)
!52 = !{!53}
!53 = !DISubrange(count: 80)
!54 = !DIGlobalVariableExpression(var: !55, expr: !DIExpression())
!55 = distinct !DIGlobalVariable(scope: null, file: !45, line: 145, type: !56, isLocal: true, isDefinition: true)
!56 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 584, elements: !57)
!57 = !{!58}
!58 = !DISubrange(count: 73)
!59 = !DIGlobalVariableExpression(var: !60, expr: !DIExpression())
!60 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !20, line: 10, type: !61, isLocal: true, isDefinition: true)
!61 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 97, baseType: !62)
!62 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !33)
!63 = !DIGlobalVariableExpression(var: !64, expr: !DIExpression())
!64 = distinct !DIGlobalVariable(name: "y", scope: !2, file: !20, line: 10, type: !61, isLocal: true, isDefinition: true)
!65 = !DICompositeType(tag: DW_TAG_array_type, baseType: !33, size: 128, elements: !66)
!66 = !{!67}
!67 = !DISubrange(count: 4)
!68 = !{i32 7, !"Dwarf Version", i32 5}
!69 = !{i32 2, !"Debug Info Version", i32 3}
!70 = !{i32 1, !"wchar_size", i32 4}
!71 = !{i32 8, !"PIC Level", i32 2}
!72 = !{i32 7, !"PIE Level", i32 2}
!73 = !{i32 7, !"uwtable", i32 2}
!74 = !{i32 7, !"frame-pointer", i32 2}
!75 = !{!"Ubuntu clang version 19.1.1 (1ubuntu1~24.04.2)"}
!76 = distinct !DISubprogram(name: "main", scope: !20, file: !20, line: 131, type: !77, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !79)
!77 = !DISubroutineType(types: !78)
!78 = !{!33}
!79 = !{}
!80 = !DILocalVariable(name: "__newthread", arg: 1, scope: !81, file: !45, line: 140, type: !84)
!81 = distinct !DISubprogram(name: "pthread_create", scope: !45, file: !45, line: 140, type: !82, scopeLine: 144, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!82 = !DISubroutineType(types: !83)
!83 = !{!33, !84, !90, !98, !101}
!84 = !DIDerivedType(tag: DW_TAG_restrict_type, baseType: !85)
!85 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !86, size: 64)
!86 = !DIDerivedType(tag: DW_TAG_typedef, name: "pthread_t", file: !45, line: 46, baseType: !87)
!87 = !DIDerivedType(tag: DW_TAG_typedef, name: "__VERIFIER_thread_t", file: !88, line: 17, baseType: !89)
!88 = !DIFile(filename: "genmc/lli/runtime-include/c/genmc_internal.h", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn", checksumkind: CSK_MD5, checksum: "37f88c3bb227dd22406a84f3efe8f28d")
!89 = !DIBasicType(name: "long", size: 64, encoding: DW_ATE_signed)
!90 = !DIDerivedType(tag: DW_TAG_restrict_type, baseType: !91)
!91 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !92, size: 64)
!92 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !93)
!93 = !DIDerivedType(tag: DW_TAG_typedef, name: "pthread_attr_t", file: !45, line: 34, baseType: !94)
!94 = !DIDerivedType(tag: DW_TAG_typedef, name: "__VERIFIER_attr_t", file: !88, line: 18, baseType: !95)
!95 = distinct !DICompositeType(tag: DW_TAG_structure_type, file: !88, line: 18, size: 32, elements: !96)
!96 = !{!97}
!97 = !DIDerivedType(tag: DW_TAG_member, name: "__private", scope: !95, file: !88, line: 18, baseType: !33, size: 32)
!98 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !99, size: 64)
!99 = !DISubroutineType(types: !100)
!100 = !{!16, !16}
!101 = !DIDerivedType(tag: DW_TAG_restrict_type, baseType: !16)
!102 = !DILocation(line: 0, scope: !81, inlinedAt: !103)
!103 = distinct !DILocation(line: 163, column: 5, scope: !76)
!104 = !DILocalVariable(name: "__attr", arg: 2, scope: !81, file: !45, line: 141, type: !90)
!105 = !DILocalVariable(name: "__start_routine", arg: 3, scope: !81, file: !45, line: 142, type: !98)
!106 = !DILocalVariable(name: "__arg", arg: 4, scope: !81, file: !45, line: 143, type: !101)
!107 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !103)
!108 = !DILocalVariable(name: "threads", scope: !76, file: !20, line: 153, type: !109)
!109 = !DICompositeType(tag: DW_TAG_array_type, baseType: !86, size: 256, elements: !66)
!110 = !DILocation(line: 0, scope: !76)
!111 = !DILocation(line: 0, scope: !81, inlinedAt: !112)
!112 = distinct !DILocation(line: 164, column: 5, scope: !76)
!113 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !112)
!114 = !DILocation(line: 0, scope: !81, inlinedAt: !115)
!115 = distinct !DILocation(line: 166, column: 5, scope: !76)
!116 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !115)
!117 = !DILocalVariable(name: "__th", arg: 1, scope: !118, file: !45, line: 161, type: !86)
!118 = distinct !DISubprogram(name: "pthread_join", scope: !45, file: !45, line: 161, type: !119, scopeLine: 162, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!119 = !DISubroutineType(types: !120)
!120 = !{!33, !86, !121}
!121 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !16, size: 64)
!122 = !DILocation(line: 0, scope: !118, inlinedAt: !123)
!123 = distinct !DILocation(line: 170, column: 5, scope: !76)
!124 = !DILocalVariable(name: "__thread_return", arg: 2, scope: !118, file: !45, line: 161, type: !121)
!125 = !DILocation(line: 163, column: 19, scope: !118, inlinedAt: !123)
!126 = !DILocalVariable(name: "__retval", scope: !118, file: !45, line: 163, type: !16)
!127 = !DILocation(line: 0, scope: !118, inlinedAt: !128)
!128 = distinct !DILocation(line: 171, column: 5, scope: !76)
!129 = !DILocation(line: 163, column: 19, scope: !118, inlinedAt: !128)
!130 = !DILocation(line: 0, scope: !118, inlinedAt: !131)
!131 = distinct !DILocation(line: 173, column: 5, scope: !76)
!132 = !DILocation(line: 163, column: 19, scope: !118, inlinedAt: !131)
!133 = !DILocation(line: 186, column: 5, scope: !76)
!134 = !DILocation(line: 189, column: 5, scope: !76)
!135 = distinct !DISubprogram(name: "publish", scope: !20, file: !20, line: 19, type: !99, scopeLine: 19, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!136 = !DILocalVariable(name: "unused", arg: 1, scope: !135, file: !20, line: 19, type: !16)
!137 = !DILocation(line: 0, scope: !135)
!138 = !DILocation(line: 23, column: 5, scope: !135)
!139 = !DILocation(line: 31, column: 5, scope: !135)
!140 = !DILocation(line: 33, column: 5, scope: !135)
!141 = distinct !DISubprogram(name: "observe", scope: !20, file: !20, line: 36, type: !99, scopeLine: 36, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!142 = !DILocalVariable(name: "unused", arg: 1, scope: !141, file: !20, line: 36, type: !16)
!143 = !DILocation(line: 0, scope: !141)
!144 = !DILocation(line: 53, column: 12, scope: !141)
!145 = !DILocalVariable(name: "flag", scope: !141, file: !20, line: 37, type: !33)
!146 = !DILocation(line: 56, column: 24, scope: !141)
!147 = !DILocalVariable(name: "active", scope: !141, file: !20, line: 56, type: !148)
!148 = !DIBasicType(name: "_Bool", size: 8, encoding: DW_ATE_boolean)
!149 = !DILocation(line: 60, column: 9, scope: !141)
!150 = !DILocation(line: 64, column: 21, scope: !151)
!151 = distinct !DILexicalBlock(scope: !152, file: !20, line: 60, column: 17)
!152 = distinct !DILexicalBlock(scope: !141, file: !20, line: 60, column: 9)
!153 = !DILocation(line: 64, column: 19, scope: !151)
!154 = !DILocation(line: 66, column: 5, scope: !151)
!155 = !DILocation(line: 67, column: 5, scope: !141)
!156 = distinct !DISubprogram(name: "extend", scope: !20, file: !20, line: 71, type: !99, scopeLine: 71, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!157 = !DILocalVariable(name: "unused", arg: 1, scope: !156, file: !20, line: 71, type: !16)
!158 = !DILocation(line: 0, scope: !156)
!159 = !DILocalVariable(name: "expected", scope: !156, file: !20, line: 72, type: !33)
!160 = !DILocation(line: 73, column: 5, scope: !156)
!161 = !DILocation(line: 75, column: 5, scope: !156)
