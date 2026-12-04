; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [15 x i8] c"result[0] != 1\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28
@x = internal global i32 0, align 4, !dbg !32
@y = internal global i32 0, align 4, !dbg !37

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !50 {
entry:
  %retval = alloca i32, align 4
  %threads = alloca [4 x i64], align 16
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %threads, metadata !54, metadata !DIExpression()), !dbg !59
  %arrayidx = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !60
  %call = call i32 @pthread_create(ptr noundef %arrayidx, ptr noundef null, ptr noundef @publish, ptr noundef null) #5, !dbg !61
  %arrayidx1 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !62
  %call2 = call i32 @pthread_create(ptr noundef %arrayidx1, ptr noundef null, ptr noundef @observe, ptr noundef null) #5, !dbg !63
  %arrayidx3 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !64
  %0 = load i64, ptr %arrayidx3, align 16, !dbg !64
  %call4 = call i32 @pthread_join(i64 noundef %0, ptr noundef null), !dbg !65
  %arrayidx5 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !66
  %1 = load i64, ptr %arrayidx5, align 8, !dbg !66
  %call6 = call i32 @pthread_join(i64 noundef %1, ptr noundef null), !dbg !67
  %2 = load i32, ptr @result, align 16, !dbg !68
  %cmp = icmp ne i32 %2, 1, !dbg !68
  br i1 %cmp, label %cond.true, label %cond.false, !dbg !68

cond.true:                                        ; preds = %entry
  br label %cond.end, !dbg !68

cond.false:                                       ; preds = %entry
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 186, ptr noundef @__PRETTY_FUNCTION__.main) #6, !dbg !68
  unreachable, !dbg !68

3:                                                ; No predecessors!
  br label %cond.end, !dbg !68

cond.end:                                         ; preds = %3, %cond.true
  ret i32 0, !dbg !69
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

; Function Attrs: nounwind
declare i32 @pthread_create(ptr noundef, ptr noundef, ptr noundef, ptr noundef) #2

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @publish(ptr noundef %unused) #0 !dbg !70 {
entry:
  %unused.addr = alloca ptr, align 8
  %.atomictmp = alloca i32, align 4
  %.atomictmp1 = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !74, metadata !DIExpression()), !dbg !75
  store i32 1, ptr %.atomictmp, align 4, !dbg !76
  %0 = load i32, ptr %.atomictmp, align 4, !dbg !76
  store atomic i32 %0, ptr @x monotonic, align 4, !dbg !76
  store i32 1, ptr %.atomictmp1, align 4, !dbg !77
  %1 = load i32, ptr %.atomictmp1, align 4, !dbg !77
  store atomic i32 %1, ptr @y release, align 4, !dbg !77
  ret ptr null, !dbg !78
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @observe(ptr noundef %unused) #0 !dbg !79 {
entry:
  %unused.addr = alloca ptr, align 8
  %flag = alloca i32, align 4
  %expected = alloca i32, align 4
  %success = alloca i8, align 1
  %.atomictmp = alloca i32, align 4
  %cmpxchg.bool = alloca i8, align 1
  %active = alloca i8, align 1
  %atomic-temp = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !80, metadata !DIExpression()), !dbg !81
  call void @llvm.dbg.declare(metadata ptr %flag, metadata !82, metadata !DIExpression()), !dbg !83
  call void @llvm.dbg.declare(metadata ptr %expected, metadata !84, metadata !DIExpression()), !dbg !85
  store i32 2, ptr %expected, align 4, !dbg !85
  call void @llvm.dbg.declare(metadata ptr %success, metadata !86, metadata !DIExpression()), !dbg !88
  store i32 3, ptr %.atomictmp, align 4, !dbg !89
  %0 = load i32, ptr %expected, align 4, !dbg !89
  %1 = load i32, ptr %.atomictmp, align 4, !dbg !89
  %2 = cmpxchg ptr @y, i32 %0, i32 %1 acq_rel acquire, align 4, !dbg !89
  %3 = extractvalue { i32, i1 } %2, 0, !dbg !89
  %4 = extractvalue { i32, i1 } %2, 1, !dbg !89
  br i1 %4, label %cmpxchg.continue, label %cmpxchg.store_expected, !dbg !89

cmpxchg.store_expected:                           ; preds = %entry
  store i32 %3, ptr %expected, align 4, !dbg !89
  br label %cmpxchg.continue, !dbg !89

cmpxchg.continue:                                 ; preds = %cmpxchg.store_expected, %entry
  %frombool = zext i1 %4 to i8, !dbg !89
  store i8 %frombool, ptr %cmpxchg.bool, align 1, !dbg !89
  %5 = load i8, ptr %cmpxchg.bool, align 1, !dbg !89
  %tobool = trunc i8 %5 to i1, !dbg !89
  %frombool1 = zext i1 %tobool to i8, !dbg !88
  store i8 %frombool1, ptr %success, align 1, !dbg !88
  %6 = load i8, ptr %success, align 1, !dbg !90
  %tobool2 = trunc i8 %6 to i1, !dbg !90
  br i1 %tobool2, label %land.end, label %land.rhs, !dbg !91

land.rhs:                                         ; preds = %cmpxchg.continue
  %7 = load i32, ptr %expected, align 4, !dbg !92
  %cmp = icmp eq i32 %7, 1, !dbg !93
  br label %land.end

land.end:                                         ; preds = %land.rhs, %cmpxchg.continue
  %8 = phi i1 [ false, %cmpxchg.continue ], [ %cmp, %land.rhs ], !dbg !94
  %land.ext = zext i1 %8 to i32, !dbg !91
  store i32 %land.ext, ptr %flag, align 4, !dbg !95
  call void @llvm.dbg.declare(metadata ptr %active, metadata !96, metadata !DIExpression()), !dbg !97
  %9 = load i32, ptr %flag, align 4, !dbg !98
  %cmp3 = icmp eq i32 %9, 1, !dbg !99
  %frombool4 = zext i1 %cmp3 to i8, !dbg !97
  store i8 %frombool4, ptr %active, align 1, !dbg !97
  %10 = load i8, ptr %active, align 1, !dbg !100
  %tobool5 = trunc i8 %10 to i1, !dbg !100
  br i1 %tobool5, label %if.then, label %if.end, !dbg !102

if.then:                                          ; preds = %land.end
  %11 = load atomic i32, ptr @x monotonic, align 4, !dbg !103
  store i32 %11, ptr %atomic-temp, align 4, !dbg !103
  %12 = load i32, ptr %atomic-temp, align 4, !dbg !103
  %tobool6 = icmp ne i32 %12, 0, !dbg !103
  %13 = zext i1 %tobool6 to i64, !dbg !103
  %cond = select i1 %tobool6, i32 2, i32 1, !dbg !103
  store i32 %cond, ptr @result, align 16, !dbg !105
  br label %if.end, !dbg !106

if.end:                                           ; preds = %if.then, %land.end
  ret ptr null, !dbg !107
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
!llvm.module.flags = !{!42, !43, !44, !45, !46, !47, !48}
!llvm.ident = !{!49}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "result", scope: !2, file: !18, line: 12, type: !39, isLocal: true, isDefinition: true)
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
!15 = !{!16, !23, !28, !0, !32, !37}
!16 = !DIGlobalVariableExpression(var: !17, expr: !DIExpression())
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 186, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 120, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 15)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 186, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 186, type: !30, isLocal: true, isDefinition: true)
!30 = !DICompositeType(tag: DW_TAG_array_type, baseType: !31, size: 120, elements: !21)
!31 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !20)
!32 = !DIGlobalVariableExpression(var: !33, expr: !DIExpression())
!33 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !34, isLocal: true, isDefinition: true)
!34 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 101, baseType: !35)
!35 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !36)
!36 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!37 = !DIGlobalVariableExpression(var: !38, expr: !DIExpression())
!38 = distinct !DIGlobalVariable(name: "y", scope: !2, file: !18, line: 10, type: !34, isLocal: true, isDefinition: true)
!39 = !DICompositeType(tag: DW_TAG_array_type, baseType: !36, size: 128, elements: !40)
!40 = !{!41}
!41 = !DISubrange(count: 4)
!42 = !{i32 7, !"Dwarf Version", i32 5}
!43 = !{i32 2, !"Debug Info Version", i32 3}
!44 = !{i32 1, !"wchar_size", i32 4}
!45 = !{i32 8, !"PIC Level", i32 2}
!46 = !{i32 7, !"PIE Level", i32 2}
!47 = !{i32 7, !"uwtable", i32 2}
!48 = !{i32 7, !"frame-pointer", i32 2}
!49 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!50 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !51, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !53)
!51 = !DISubroutineType(types: !52)
!52 = !{!36}
!53 = !{}
!54 = !DILocalVariable(name: "threads", scope: !50, file: !18, line: 153, type: !55)
!55 = !DICompositeType(tag: DW_TAG_array_type, baseType: !56, size: 256, elements: !40)
!56 = !DIDerivedType(tag: DW_TAG_typedef, name: "pthread_t", file: !57, line: 27, baseType: !58)
!57 = !DIFile(filename: "/usr/include/x86_64-linux-gnu/bits/pthreadtypes.h", directory: "", checksumkind: CSK_MD5, checksum: "8a5acdbeec491eca11cf81cb1ef77ea7")
!58 = !DIBasicType(name: "unsigned long", size: 64, encoding: DW_ATE_unsigned)
!59 = !DILocation(line: 153, column: 15, scope: !50)
!60 = !DILocation(line: 163, column: 21, scope: !50)
!61 = !DILocation(line: 163, column: 5, scope: !50)
!62 = !DILocation(line: 164, column: 21, scope: !50)
!63 = !DILocation(line: 164, column: 5, scope: !50)
!64 = !DILocation(line: 170, column: 18, scope: !50)
!65 = !DILocation(line: 170, column: 5, scope: !50)
!66 = !DILocation(line: 171, column: 18, scope: !50)
!67 = !DILocation(line: 171, column: 5, scope: !50)
!68 = !DILocation(line: 186, column: 5, scope: !50)
!69 = !DILocation(line: 189, column: 5, scope: !50)
!70 = distinct !DISubprogram(name: "publish", scope: !18, file: !18, line: 19, type: !71, scopeLine: 19, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !53)
!71 = !DISubroutineType(types: !72)
!72 = !{!73, !73}
!73 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: null, size: 64)
!74 = !DILocalVariable(name: "unused", arg: 1, scope: !70, file: !18, line: 19, type: !73)
!75 = !DILocation(line: 19, column: 28, scope: !70)
!76 = !DILocation(line: 23, column: 5, scope: !70)
!77 = !DILocation(line: 31, column: 5, scope: !70)
!78 = !DILocation(line: 33, column: 5, scope: !70)
!79 = distinct !DISubprogram(name: "observe", scope: !18, file: !18, line: 36, type: !71, scopeLine: 36, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !53)
!80 = !DILocalVariable(name: "unused", arg: 1, scope: !79, file: !18, line: 36, type: !73)
!81 = !DILocation(line: 36, column: 28, scope: !79)
!82 = !DILocalVariable(name: "flag", scope: !79, file: !18, line: 37, type: !36)
!83 = !DILocation(line: 37, column: 9, scope: !79)
!84 = !DILocalVariable(name: "expected", scope: !79, file: !18, line: 48, type: !36)
!85 = !DILocation(line: 48, column: 9, scope: !79)
!86 = !DILocalVariable(name: "success", scope: !79, file: !18, line: 49, type: !87)
!87 = !DIBasicType(name: "_Bool", size: 8, encoding: DW_ATE_boolean)
!88 = !DILocation(line: 49, column: 10, scope: !79)
!89 = !DILocation(line: 49, column: 20, scope: !79)
!90 = !DILocation(line: 51, column: 13, scope: !79)
!91 = !DILocation(line: 51, column: 21, scope: !79)
!92 = !DILocation(line: 51, column: 24, scope: !79)
!93 = !DILocation(line: 51, column: 33, scope: !79)
!94 = !DILocation(line: 0, scope: !79)
!95 = !DILocation(line: 51, column: 10, scope: !79)
!96 = !DILocalVariable(name: "active", scope: !79, file: !18, line: 58, type: !87)
!97 = !DILocation(line: 58, column: 10, scope: !79)
!98 = !DILocation(line: 58, column: 19, scope: !79)
!99 = !DILocation(line: 58, column: 24, scope: !79)
!100 = !DILocation(line: 60, column: 9, scope: !101)
!101 = distinct !DILexicalBlock(scope: !79, file: !18, line: 60, column: 9)
!102 = !DILocation(line: 60, column: 9, scope: !79)
!103 = !DILocation(line: 64, column: 21, scope: !104)
!104 = distinct !DILexicalBlock(scope: !101, file: !18, line: 60, column: 17)
!105 = !DILocation(line: 64, column: 19, scope: !104)
!106 = !DILocation(line: 66, column: 5, scope: !104)
!107 = !DILocation(line: 67, column: 5, scope: !79)
