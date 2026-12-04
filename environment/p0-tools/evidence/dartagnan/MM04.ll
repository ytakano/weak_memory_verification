; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [33 x i8] c"result[0] != 1 || result[1] != 1\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28
@x = internal global i32 0, align 4, !dbg !34
@y = internal global i32 0, align 4, !dbg !39

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !52 {
entry:
  %retval = alloca i32, align 4
  %threads = alloca [4 x i64], align 16
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %threads, metadata !56, metadata !DIExpression()), !dbg !61
  %arrayidx = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !62
  %call = call i32 @pthread_create(ptr noundef %arrayidx, ptr noundef null, ptr noundef @write_x, ptr noundef null) #5, !dbg !63
  %arrayidx1 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !64
  %call2 = call i32 @pthread_create(ptr noundef %arrayidx1, ptr noundef null, ptr noundef @write_y, ptr noundef null) #5, !dbg !65
  %arrayidx3 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 2, !dbg !66
  %call4 = call i32 @pthread_create(ptr noundef %arrayidx3, ptr noundef null, ptr noundef @read_xy, ptr noundef null) #5, !dbg !67
  %arrayidx5 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 3, !dbg !68
  %call6 = call i32 @pthread_create(ptr noundef %arrayidx5, ptr noundef null, ptr noundef @read_yx, ptr noundef null) #5, !dbg !69
  %arrayidx7 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !70
  %0 = load i64, ptr %arrayidx7, align 16, !dbg !70
  %call8 = call i32 @pthread_join(i64 noundef %0, ptr noundef null), !dbg !71
  %arrayidx9 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !72
  %1 = load i64, ptr %arrayidx9, align 8, !dbg !72
  %call10 = call i32 @pthread_join(i64 noundef %1, ptr noundef null), !dbg !73
  %arrayidx11 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 2, !dbg !74
  %2 = load i64, ptr %arrayidx11, align 16, !dbg !74
  %call12 = call i32 @pthread_join(i64 noundef %2, ptr noundef null), !dbg !75
  %arrayidx13 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 3, !dbg !76
  %3 = load i64, ptr %arrayidx13, align 8, !dbg !76
  %call14 = call i32 @pthread_join(i64 noundef %3, ptr noundef null), !dbg !77
  %4 = load i32, ptr @result, align 16, !dbg !78
  %cmp = icmp ne i32 %4, 1, !dbg !78
  br i1 %cmp, label %cond.true, label %lor.lhs.false, !dbg !78

lor.lhs.false:                                    ; preds = %entry
  %5 = load i32, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !78
  %cmp15 = icmp ne i32 %5, 1, !dbg !78
  br i1 %cmp15, label %cond.true, label %cond.false, !dbg !78

cond.true:                                        ; preds = %lor.lhs.false, %entry
  br label %cond.end, !dbg !78

cond.false:                                       ; preds = %lor.lhs.false
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 184, ptr noundef @__PRETTY_FUNCTION__.main) #6, !dbg !78
  unreachable, !dbg !78

6:                                                ; No predecessors!
  br label %cond.end, !dbg !78

cond.end:                                         ; preds = %6, %cond.true
  ret i32 0, !dbg !79
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

; Function Attrs: nounwind
declare i32 @pthread_create(ptr noundef, ptr noundef, ptr noundef, ptr noundef) #2

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @write_x(ptr noundef %unused) #0 !dbg !80 {
entry:
  %unused.addr = alloca ptr, align 8
  %.atomictmp = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !84, metadata !DIExpression()), !dbg !85
  store i32 1, ptr %.atomictmp, align 4, !dbg !86
  %0 = load i32, ptr %.atomictmp, align 4, !dbg !86
  store atomic i32 %0, ptr @x monotonic, align 4, !dbg !86
  ret ptr null, !dbg !87
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @write_y(ptr noundef %unused) #0 !dbg !88 {
entry:
  %unused.addr = alloca ptr, align 8
  %.atomictmp = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !89, metadata !DIExpression()), !dbg !90
  store i32 1, ptr %.atomictmp, align 4, !dbg !91
  %0 = load i32, ptr %.atomictmp, align 4, !dbg !91
  store atomic i32 %0, ptr @y monotonic, align 4, !dbg !91
  ret ptr null, !dbg !92
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @read_xy(ptr noundef %unused) #0 !dbg !93 {
entry:
  %unused.addr = alloca ptr, align 8
  %first = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %second = alloca i32, align 4
  %atomic-temp1 = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !94, metadata !DIExpression()), !dbg !95
  call void @llvm.dbg.declare(metadata ptr %first, metadata !96, metadata !DIExpression()), !dbg !97
  %0 = load atomic i32, ptr @x monotonic, align 4, !dbg !98
  store i32 %0, ptr %atomic-temp, align 4, !dbg !98
  %1 = load i32, ptr %atomic-temp, align 4, !dbg !98
  store i32 %1, ptr %first, align 4, !dbg !97
  call void @llvm.dbg.declare(metadata ptr %second, metadata !99, metadata !DIExpression()), !dbg !100
  %2 = load atomic i32, ptr @y monotonic, align 4, !dbg !101
  store i32 %2, ptr %atomic-temp1, align 4, !dbg !101
  %3 = load i32, ptr %atomic-temp1, align 4, !dbg !101
  store i32 %3, ptr %second, align 4, !dbg !100
  %4 = load i32, ptr %first, align 4, !dbg !102
  %cmp = icmp eq i32 %4, 1, !dbg !103
  br i1 %cmp, label %land.rhs, label %land.end, !dbg !104

land.rhs:                                         ; preds = %entry
  %5 = load i32, ptr %second, align 4, !dbg !105
  %cmp2 = icmp eq i32 %5, 0, !dbg !106
  br label %land.end

land.end:                                         ; preds = %land.rhs, %entry
  %6 = phi i1 [ false, %entry ], [ %cmp2, %land.rhs ], !dbg !107
  %land.ext = zext i1 %6 to i32, !dbg !104
  store i32 %land.ext, ptr @result, align 16, !dbg !108
  ret ptr null, !dbg !109
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @read_yx(ptr noundef %unused) #0 !dbg !110 {
entry:
  %unused.addr = alloca ptr, align 8
  %first = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %second = alloca i32, align 4
  %atomic-temp1 = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !111, metadata !DIExpression()), !dbg !112
  call void @llvm.dbg.declare(metadata ptr %first, metadata !113, metadata !DIExpression()), !dbg !114
  %0 = load atomic i32, ptr @y monotonic, align 4, !dbg !115
  store i32 %0, ptr %atomic-temp, align 4, !dbg !115
  %1 = load i32, ptr %atomic-temp, align 4, !dbg !115
  store i32 %1, ptr %first, align 4, !dbg !114
  call void @llvm.dbg.declare(metadata ptr %second, metadata !116, metadata !DIExpression()), !dbg !117
  %2 = load atomic i32, ptr @x monotonic, align 4, !dbg !118
  store i32 %2, ptr %atomic-temp1, align 4, !dbg !118
  %3 = load i32, ptr %atomic-temp1, align 4, !dbg !118
  store i32 %3, ptr %second, align 4, !dbg !117
  %4 = load i32, ptr %first, align 4, !dbg !119
  %cmp = icmp eq i32 %4, 1, !dbg !120
  br i1 %cmp, label %land.rhs, label %land.end, !dbg !121

land.rhs:                                         ; preds = %entry
  %5 = load i32, ptr %second, align 4, !dbg !122
  %cmp2 = icmp eq i32 %5, 0, !dbg !123
  br label %land.end

land.end:                                         ; preds = %land.rhs, %entry
  %6 = phi i1 [ false, %entry ], [ %cmp2, %land.rhs ], !dbg !124
  %land.ext = zext i1 %6 to i32, !dbg !121
  store i32 %land.ext, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !125
  ret ptr null, !dbg !126
}

declare i32 @pthread_join(i64 noundef, ptr noundef) #3

; Function Attrs: noreturn nounwind
declare void @__assert_fail(ptr noundef, ptr noundef, i32 noundef, ptr noundef) #4

attributes #0 = { noinline nounwind optnone uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #2 = { nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { noreturn nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #5 = { nounwind }
attributes #6 = { noreturn nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!44, !45, !46, !47, !48, !49, !50}
!llvm.ident = !{!51}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "result", scope: !2, file: !18, line: 12, type: !41, isLocal: true, isDefinition: true)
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
!15 = !{!16, !23, !28, !0, !34, !39}
!16 = !DIGlobalVariableExpression(var: !17, expr: !DIExpression())
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 264, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 33)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !30, isLocal: true, isDefinition: true)
!30 = !DICompositeType(tag: DW_TAG_array_type, baseType: !31, size: 120, elements: !32)
!31 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !20)
!32 = !{!33}
!33 = !DISubrange(count: 15)
!34 = !DIGlobalVariableExpression(var: !35, expr: !DIExpression())
!35 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !36, isLocal: true, isDefinition: true)
!36 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 101, baseType: !37)
!37 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !38)
!38 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!39 = !DIGlobalVariableExpression(var: !40, expr: !DIExpression())
!40 = distinct !DIGlobalVariable(name: "y", scope: !2, file: !18, line: 10, type: !36, isLocal: true, isDefinition: true)
!41 = !DICompositeType(tag: DW_TAG_array_type, baseType: !38, size: 128, elements: !42)
!42 = !{!43}
!43 = !DISubrange(count: 4)
!44 = !{i32 7, !"Dwarf Version", i32 5}
!45 = !{i32 2, !"Debug Info Version", i32 3}
!46 = !{i32 1, !"wchar_size", i32 4}
!47 = !{i32 8, !"PIC Level", i32 2}
!48 = !{i32 7, !"PIE Level", i32 2}
!49 = !{i32 7, !"uwtable", i32 2}
!50 = !{i32 7, !"frame-pointer", i32 2}
!51 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!52 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !53, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !55)
!53 = !DISubroutineType(types: !54)
!54 = !{!38}
!55 = !{}
!56 = !DILocalVariable(name: "threads", scope: !52, file: !18, line: 153, type: !57)
!57 = !DICompositeType(tag: DW_TAG_array_type, baseType: !58, size: 256, elements: !42)
!58 = !DIDerivedType(tag: DW_TAG_typedef, name: "pthread_t", file: !59, line: 27, baseType: !60)
!59 = !DIFile(filename: "/usr/include/x86_64-linux-gnu/bits/pthreadtypes.h", directory: "", checksumkind: CSK_MD5, checksum: "8a5acdbeec491eca11cf81cb1ef77ea7")
!60 = !DIBasicType(name: "unsigned long", size: 64, encoding: DW_ATE_unsigned)
!61 = !DILocation(line: 153, column: 15, scope: !52)
!62 = !DILocation(line: 158, column: 21, scope: !52)
!63 = !DILocation(line: 158, column: 5, scope: !52)
!64 = !DILocation(line: 159, column: 21, scope: !52)
!65 = !DILocation(line: 159, column: 5, scope: !52)
!66 = !DILocation(line: 160, column: 21, scope: !52)
!67 = !DILocation(line: 160, column: 5, scope: !52)
!68 = !DILocation(line: 161, column: 21, scope: !52)
!69 = !DILocation(line: 161, column: 5, scope: !52)
!70 = !DILocation(line: 170, column: 18, scope: !52)
!71 = !DILocation(line: 170, column: 5, scope: !52)
!72 = !DILocation(line: 171, column: 18, scope: !52)
!73 = !DILocation(line: 171, column: 5, scope: !52)
!74 = !DILocation(line: 173, column: 18, scope: !52)
!75 = !DILocation(line: 173, column: 5, scope: !52)
!76 = !DILocation(line: 176, column: 18, scope: !52)
!77 = !DILocation(line: 176, column: 5, scope: !52)
!78 = !DILocation(line: 184, column: 5, scope: !52)
!79 = !DILocation(line: 189, column: 5, scope: !52)
!80 = distinct !DISubprogram(name: "write_x", scope: !18, file: !18, line: 109, type: !81, scopeLine: 109, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!81 = !DISubroutineType(types: !82)
!82 = !{!83, !83}
!83 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: null, size: 64)
!84 = !DILocalVariable(name: "unused", arg: 1, scope: !80, file: !18, line: 109, type: !83)
!85 = !DILocation(line: 109, column: 28, scope: !80)
!86 = !DILocation(line: 110, column: 5, scope: !80)
!87 = !DILocation(line: 111, column: 5, scope: !80)
!88 = distinct !DISubprogram(name: "write_y", scope: !18, file: !18, line: 113, type: !81, scopeLine: 113, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!89 = !DILocalVariable(name: "unused", arg: 1, scope: !88, file: !18, line: 113, type: !83)
!90 = !DILocation(line: 113, column: 28, scope: !88)
!91 = !DILocation(line: 114, column: 5, scope: !88)
!92 = !DILocation(line: 115, column: 5, scope: !88)
!93 = distinct !DISubprogram(name: "read_xy", scope: !18, file: !18, line: 117, type: !81, scopeLine: 117, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!94 = !DILocalVariable(name: "unused", arg: 1, scope: !93, file: !18, line: 117, type: !83)
!95 = !DILocation(line: 117, column: 28, scope: !93)
!96 = !DILocalVariable(name: "first", scope: !93, file: !18, line: 118, type: !38)
!97 = !DILocation(line: 118, column: 9, scope: !93)
!98 = !DILocation(line: 118, column: 17, scope: !93)
!99 = !DILocalVariable(name: "second", scope: !93, file: !18, line: 119, type: !38)
!100 = !DILocation(line: 119, column: 9, scope: !93)
!101 = !DILocation(line: 119, column: 18, scope: !93)
!102 = !DILocation(line: 120, column: 17, scope: !93)
!103 = !DILocation(line: 120, column: 23, scope: !93)
!104 = !DILocation(line: 120, column: 28, scope: !93)
!105 = !DILocation(line: 120, column: 31, scope: !93)
!106 = !DILocation(line: 120, column: 38, scope: !93)
!107 = !DILocation(line: 0, scope: !93)
!108 = !DILocation(line: 120, column: 15, scope: !93)
!109 = !DILocation(line: 121, column: 5, scope: !93)
!110 = distinct !DISubprogram(name: "read_yx", scope: !18, file: !18, line: 123, type: !81, scopeLine: 123, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!111 = !DILocalVariable(name: "unused", arg: 1, scope: !110, file: !18, line: 123, type: !83)
!112 = !DILocation(line: 123, column: 28, scope: !110)
!113 = !DILocalVariable(name: "first", scope: !110, file: !18, line: 124, type: !38)
!114 = !DILocation(line: 124, column: 9, scope: !110)
!115 = !DILocation(line: 124, column: 17, scope: !110)
!116 = !DILocalVariable(name: "second", scope: !110, file: !18, line: 125, type: !38)
!117 = !DILocation(line: 125, column: 9, scope: !110)
!118 = !DILocation(line: 125, column: 18, scope: !110)
!119 = !DILocation(line: 126, column: 17, scope: !110)
!120 = !DILocation(line: 126, column: 23, scope: !110)
!121 = !DILocation(line: 126, column: 28, scope: !110)
!122 = !DILocation(line: 126, column: 31, scope: !110)
!123 = !DILocation(line: 126, column: 38, scope: !110)
!124 = !DILocation(line: 0, scope: !110)
!125 = !DILocation(line: 126, column: 15, scope: !110)
!126 = !DILocation(line: 127, column: 5, scope: !110)
