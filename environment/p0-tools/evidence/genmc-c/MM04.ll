; ModuleID = '/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/genmc-c/tmp/__genmc.ll.jtUZMO'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [33 x i8] c"result[0] != 1 || result[1] != 1\00", align 1, !dbg !18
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
    #dbg_value(ptr @write_x, !105, !DIExpression(), !102)
    #dbg_value(ptr null, !106, !DIExpression(), !102)
  %call.i42 = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @write_x, ptr noundef null) #3, !dbg !107
  %conv.i43 = sext i32 %call.i42 to i64, !dbg !107
    #dbg_value(i64 %conv.i43, !108, !DIExpression(DW_OP_LLVM_fragment, 0, 64), !110)
    #dbg_value(ptr undef, !80, !DIExpression(), !111)
    #dbg_value(ptr null, !104, !DIExpression(), !111)
    #dbg_value(ptr @write_y, !105, !DIExpression(), !111)
    #dbg_value(ptr null, !106, !DIExpression(), !111)
  %call.i32 = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @write_y, ptr noundef null) #3, !dbg !113
  %conv.i33 = sext i32 %call.i32 to i64, !dbg !113
    #dbg_value(i64 %conv.i33, !108, !DIExpression(DW_OP_LLVM_fragment, 64, 64), !110)
    #dbg_value(ptr undef, !80, !DIExpression(), !114)
    #dbg_value(ptr null, !104, !DIExpression(), !114)
    #dbg_value(ptr @read_xy, !105, !DIExpression(), !114)
    #dbg_value(ptr null, !106, !DIExpression(), !114)
  %call.i22 = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @read_xy, ptr noundef null) #3, !dbg !116
  %conv.i23 = sext i32 %call.i22 to i64, !dbg !116
    #dbg_value(i64 %conv.i23, !108, !DIExpression(DW_OP_LLVM_fragment, 128, 64), !110)
    #dbg_value(ptr undef, !80, !DIExpression(), !117)
    #dbg_value(ptr null, !104, !DIExpression(), !117)
    #dbg_value(ptr @read_yx, !105, !DIExpression(), !117)
    #dbg_value(ptr null, !106, !DIExpression(), !117)
  %call.i = call i32 @__VERIFIER_thread_create(ptr noundef null, ptr noundef @read_yx, ptr noundef null) #3, !dbg !119
  %conv.i = sext i32 %call.i to i64, !dbg !119
    #dbg_value(i64 %conv.i, !108, !DIExpression(DW_OP_LLVM_fragment, 192, 64), !110)
    #dbg_value(i64 %conv.i43, !120, !DIExpression(), !125)
    #dbg_value(ptr null, !127, !DIExpression(), !125)
  %call.i65 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i43) #3, !dbg !128
    #dbg_value(ptr %call.i65, !129, !DIExpression(), !125)
    #dbg_value(i64 %conv.i33, !120, !DIExpression(), !130)
    #dbg_value(ptr null, !127, !DIExpression(), !130)
  %call.i58 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i33) #3, !dbg !132
    #dbg_value(ptr %call.i58, !129, !DIExpression(), !130)
    #dbg_value(i64 %conv.i23, !120, !DIExpression(), !133)
    #dbg_value(ptr null, !127, !DIExpression(), !133)
  %call.i51 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i23) #3, !dbg !135
    #dbg_value(ptr %call.i51, !129, !DIExpression(), !133)
    #dbg_value(i64 %conv.i, !120, !DIExpression(), !136)
    #dbg_value(ptr null, !127, !DIExpression(), !136)
  %call.i46 = call ptr @__VERIFIER_thread_join(i64 noundef %conv.i) #3, !dbg !138
    #dbg_value(ptr %call.i46, !129, !DIExpression(), !136)
  %0 = load i32, ptr @result, align 16, !dbg !139
  %cmp = icmp ne i32 %0, 1, !dbg !139
  br i1 %cmp, label %cond.end, label %lor.lhs.false, !dbg !139

lor.lhs.false:                                    ; preds = %pthread_join.exit
  %1 = load i32, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !139
  %cmp15 = icmp ne i32 %1, 1, !dbg !139
  br i1 %cmp15, label %cond.end, label %cond.false, !dbg !139

cond.false:                                       ; preds = %lor.lhs.false
  call void @__VERIFIER_assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 184) #3, !dbg !139
  br label %cond.end, !dbg !139

cond.end:                                         ; preds = %pthread_join.exit, %lor.lhs.false, %cond.false
  ret i32 0, !dbg !140
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @write_x(ptr %unused) #0 !dbg !141 {
entry:
    #dbg_value(ptr poison, !142, !DIExpression(), !143)
  store atomic i32 1, ptr @x monotonic, align 4, !dbg !144
  ret ptr null, !dbg !145
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @write_y(ptr %unused) #0 !dbg !146 {
entry:
    #dbg_value(ptr poison, !147, !DIExpression(), !148)
  store atomic i32 1, ptr @y monotonic, align 4, !dbg !149
  ret ptr null, !dbg !150
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @read_xy(ptr %unused) #0 !dbg !151 {
entry:
    #dbg_value(ptr poison, !152, !DIExpression(), !153)
  %0 = load atomic i32, ptr @x monotonic, align 4, !dbg !154
    #dbg_value(i32 %0, !155, !DIExpression(), !153)
  %1 = load atomic i32, ptr @y monotonic, align 4, !dbg !156
    #dbg_value(i32 %1, !157, !DIExpression(), !153)
  %cmp = icmp eq i32 %0, 1, !dbg !158
  br i1 %cmp, label %land.rhs, label %land.end, !dbg !159

land.rhs:                                         ; preds = %entry
  %cmp2 = icmp eq i32 %1, 0, !dbg !160
  br label %land.end

land.end:                                         ; preds = %land.rhs, %entry
  %2 = phi i1 [ false, %entry ], [ %cmp2, %land.rhs ], !dbg !153
  %land.ext = zext i1 %2 to i32, !dbg !159
  store i32 %land.ext, ptr @result, align 16, !dbg !161
  ret ptr null, !dbg !162
}

; Function Attrs: noinline nounwind uwtable
define internal ptr @read_yx(ptr %unused) #0 !dbg !163 {
entry:
    #dbg_value(ptr poison, !164, !DIExpression(), !165)
  %0 = load atomic i32, ptr @y monotonic, align 4, !dbg !166
    #dbg_value(i32 %0, !167, !DIExpression(), !165)
  %1 = load atomic i32, ptr @x monotonic, align 4, !dbg !168
    #dbg_value(i32 %1, !169, !DIExpression(), !165)
  %cmp = icmp eq i32 %0, 1, !dbg !170
  br i1 %cmp, label %land.rhs, label %land.end, !dbg !171

land.rhs:                                         ; preds = %entry
  %cmp2 = icmp eq i32 %1, 0, !dbg !172
  br label %land.end

land.end:                                         ; preds = %land.rhs, %entry
  %2 = phi i1 [ false, %entry ], [ %cmp2, %land.rhs ], !dbg !165
  %land.ext = zext i1 %2 to i32, !dbg !171
  store i32 %land.ext, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !173
  ret ptr null, !dbg !174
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
!19 = distinct !DIGlobalVariable(scope: null, file: !20, line: 184, type: !21, isLocal: true, isDefinition: true)
!20 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!21 = !DICompositeType(tag: DW_TAG_array_type, baseType: !22, size: 264, elements: !23)
!22 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!23 = !{!24}
!24 = !DISubrange(count: 33)
!25 = !DIGlobalVariableExpression(var: !26, expr: !DIExpression())
!26 = distinct !DIGlobalVariable(scope: null, file: !20, line: 184, type: !27, isLocal: true, isDefinition: true)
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
!103 = distinct !DILocation(line: 158, column: 5, scope: !76)
!104 = !DILocalVariable(name: "__attr", arg: 2, scope: !81, file: !45, line: 141, type: !90)
!105 = !DILocalVariable(name: "__start_routine", arg: 3, scope: !81, file: !45, line: 142, type: !98)
!106 = !DILocalVariable(name: "__arg", arg: 4, scope: !81, file: !45, line: 143, type: !101)
!107 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !103)
!108 = !DILocalVariable(name: "threads", scope: !76, file: !20, line: 153, type: !109)
!109 = !DICompositeType(tag: DW_TAG_array_type, baseType: !86, size: 256, elements: !66)
!110 = !DILocation(line: 0, scope: !76)
!111 = !DILocation(line: 0, scope: !81, inlinedAt: !112)
!112 = distinct !DILocation(line: 159, column: 5, scope: !76)
!113 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !112)
!114 = !DILocation(line: 0, scope: !81, inlinedAt: !115)
!115 = distinct !DILocation(line: 160, column: 5, scope: !76)
!116 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !115)
!117 = !DILocation(line: 0, scope: !81, inlinedAt: !118)
!118 = distinct !DILocation(line: 161, column: 5, scope: !76)
!119 = !DILocation(line: 146, column: 19, scope: !81, inlinedAt: !118)
!120 = !DILocalVariable(name: "__th", arg: 1, scope: !121, file: !45, line: 161, type: !86)
!121 = distinct !DISubprogram(name: "pthread_join", scope: !45, file: !45, line: 161, type: !122, scopeLine: 162, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!122 = !DISubroutineType(types: !123)
!123 = !{!33, !86, !124}
!124 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !16, size: 64)
!125 = !DILocation(line: 0, scope: !121, inlinedAt: !126)
!126 = distinct !DILocation(line: 170, column: 5, scope: !76)
!127 = !DILocalVariable(name: "__thread_return", arg: 2, scope: !121, file: !45, line: 161, type: !124)
!128 = !DILocation(line: 163, column: 19, scope: !121, inlinedAt: !126)
!129 = !DILocalVariable(name: "__retval", scope: !121, file: !45, line: 163, type: !16)
!130 = !DILocation(line: 0, scope: !121, inlinedAt: !131)
!131 = distinct !DILocation(line: 171, column: 5, scope: !76)
!132 = !DILocation(line: 163, column: 19, scope: !121, inlinedAt: !131)
!133 = !DILocation(line: 0, scope: !121, inlinedAt: !134)
!134 = distinct !DILocation(line: 173, column: 5, scope: !76)
!135 = !DILocation(line: 163, column: 19, scope: !121, inlinedAt: !134)
!136 = !DILocation(line: 0, scope: !121, inlinedAt: !137)
!137 = distinct !DILocation(line: 176, column: 5, scope: !76)
!138 = !DILocation(line: 163, column: 19, scope: !121, inlinedAt: !137)
!139 = !DILocation(line: 184, column: 5, scope: !76)
!140 = !DILocation(line: 189, column: 5, scope: !76)
!141 = distinct !DISubprogram(name: "write_x", scope: !20, file: !20, line: 109, type: !99, scopeLine: 109, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!142 = !DILocalVariable(name: "unused", arg: 1, scope: !141, file: !20, line: 109, type: !16)
!143 = !DILocation(line: 0, scope: !141)
!144 = !DILocation(line: 110, column: 5, scope: !141)
!145 = !DILocation(line: 111, column: 5, scope: !141)
!146 = distinct !DISubprogram(name: "write_y", scope: !20, file: !20, line: 113, type: !99, scopeLine: 113, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!147 = !DILocalVariable(name: "unused", arg: 1, scope: !146, file: !20, line: 113, type: !16)
!148 = !DILocation(line: 0, scope: !146)
!149 = !DILocation(line: 114, column: 5, scope: !146)
!150 = !DILocation(line: 115, column: 5, scope: !146)
!151 = distinct !DISubprogram(name: "read_xy", scope: !20, file: !20, line: 117, type: !99, scopeLine: 117, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!152 = !DILocalVariable(name: "unused", arg: 1, scope: !151, file: !20, line: 117, type: !16)
!153 = !DILocation(line: 0, scope: !151)
!154 = !DILocation(line: 118, column: 17, scope: !151)
!155 = !DILocalVariable(name: "first", scope: !151, file: !20, line: 118, type: !33)
!156 = !DILocation(line: 119, column: 18, scope: !151)
!157 = !DILocalVariable(name: "second", scope: !151, file: !20, line: 119, type: !33)
!158 = !DILocation(line: 120, column: 23, scope: !151)
!159 = !DILocation(line: 120, column: 28, scope: !151)
!160 = !DILocation(line: 120, column: 38, scope: !151)
!161 = !DILocation(line: 120, column: 15, scope: !151)
!162 = !DILocation(line: 121, column: 5, scope: !151)
!163 = distinct !DISubprogram(name: "read_yx", scope: !20, file: !20, line: 123, type: !99, scopeLine: 123, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !79)
!164 = !DILocalVariable(name: "unused", arg: 1, scope: !163, file: !20, line: 123, type: !16)
!165 = !DILocation(line: 0, scope: !163)
!166 = !DILocation(line: 124, column: 17, scope: !163)
!167 = !DILocalVariable(name: "first", scope: !163, file: !20, line: 124, type: !33)
!168 = !DILocation(line: 125, column: 18, scope: !163)
!169 = !DILocalVariable(name: "second", scope: !163, file: !20, line: 125, type: !33)
!170 = !DILocation(line: 126, column: 23, scope: !163)
!171 = !DILocation(line: 126, column: 28, scope: !163)
!172 = !DILocation(line: 126, column: 38, scope: !163)
!173 = !DILocation(line: 126, column: 15, scope: !163)
!174 = !DILocation(line: 127, column: 5, scope: !163)
