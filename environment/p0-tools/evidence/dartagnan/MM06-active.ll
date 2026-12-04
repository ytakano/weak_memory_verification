; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [15 x i8] c"result[0] != 2\00", align 1, !dbg !16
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
  %arrayidx3 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 2, !dbg !64
  %call4 = call i32 @pthread_create(ptr noundef %arrayidx3, ptr noundef null, ptr noundef @extend, ptr noundef null) #5, !dbg !65
  %arrayidx5 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !66
  %0 = load i64, ptr %arrayidx5, align 16, !dbg !66
  %call6 = call i32 @pthread_join(i64 noundef %0, ptr noundef null), !dbg !67
  %arrayidx7 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !68
  %1 = load i64, ptr %arrayidx7, align 8, !dbg !68
  %call8 = call i32 @pthread_join(i64 noundef %1, ptr noundef null), !dbg !69
  %arrayidx9 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 2, !dbg !70
  %2 = load i64, ptr %arrayidx9, align 16, !dbg !70
  %call10 = call i32 @pthread_join(i64 noundef %2, ptr noundef null), !dbg !71
  %3 = load i32, ptr @result, align 16, !dbg !72
  %cmp = icmp ne i32 %3, 2, !dbg !72
  br i1 %cmp, label %cond.true, label %cond.false, !dbg !72

cond.true:                                        ; preds = %entry
  br label %cond.end, !dbg !72

cond.false:                                       ; preds = %entry
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 180, ptr noundef @__PRETTY_FUNCTION__.main) #6, !dbg !72
  unreachable, !dbg !72

4:                                                ; No predecessors!
  br label %cond.end, !dbg !72

cond.end:                                         ; preds = %4, %cond.true
  ret i32 0, !dbg !73
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

; Function Attrs: nounwind
declare i32 @pthread_create(ptr noundef, ptr noundef, ptr noundef, ptr noundef) #2

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @publish(ptr noundef %unused) #0 !dbg !74 {
entry:
  %unused.addr = alloca ptr, align 8
  %.atomictmp = alloca i32, align 4
  %.atomictmp1 = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !78, metadata !DIExpression()), !dbg !79
  store i32 1, ptr %.atomictmp, align 4, !dbg !80
  %0 = load i32, ptr %.atomictmp, align 4, !dbg !80
  store atomic i32 %0, ptr @x monotonic, align 4, !dbg !80
  store i32 1, ptr %.atomictmp1, align 4, !dbg !81
  %1 = load i32, ptr %.atomictmp1, align 4, !dbg !81
  store atomic i32 %1, ptr @y release, align 4, !dbg !81
  ret ptr null, !dbg !82
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @observe(ptr noundef %unused) #0 !dbg !83 {
entry:
  %unused.addr = alloca ptr, align 8
  %flag = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %active = alloca i8, align 1
  %atomic-temp1 = alloca i32, align 4
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !84, metadata !DIExpression()), !dbg !85
  call void @llvm.dbg.declare(metadata ptr %flag, metadata !86, metadata !DIExpression()), !dbg !87
  %0 = load atomic i32, ptr @y acquire, align 4, !dbg !88
  store i32 %0, ptr %atomic-temp, align 4, !dbg !88
  %1 = load i32, ptr %atomic-temp, align 4, !dbg !88
  store i32 %1, ptr %flag, align 4, !dbg !89
  call void @llvm.dbg.declare(metadata ptr %active, metadata !90, metadata !DIExpression()), !dbg !92
  %2 = load i32, ptr %flag, align 4, !dbg !93
  %cmp = icmp eq i32 %2, 2, !dbg !94
  %frombool = zext i1 %cmp to i8, !dbg !92
  store i8 %frombool, ptr %active, align 1, !dbg !92
  %3 = load i8, ptr %active, align 1, !dbg !95
  %tobool = trunc i8 %3 to i1, !dbg !95
  br i1 %tobool, label %if.then, label %if.end, !dbg !97

if.then:                                          ; preds = %entry
  %4 = load atomic i32, ptr @x monotonic, align 4, !dbg !98
  store i32 %4, ptr %atomic-temp1, align 4, !dbg !98
  %5 = load i32, ptr %atomic-temp1, align 4, !dbg !98
  %tobool2 = icmp ne i32 %5, 0, !dbg !98
  %6 = zext i1 %tobool2 to i64, !dbg !98
  %cond = select i1 %tobool2, i32 2, i32 1, !dbg !98
  store i32 %cond, ptr @result, align 16, !dbg !100
  br label %if.end, !dbg !101

if.end:                                           ; preds = %if.then, %entry
  ret ptr null, !dbg !102
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @extend(ptr noundef %unused) #0 !dbg !103 {
entry:
  %unused.addr = alloca ptr, align 8
  %expected = alloca i32, align 4
  %.atomictmp = alloca i32, align 4
  %cmpxchg.bool = alloca i8, align 1
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !104, metadata !DIExpression()), !dbg !105
  call void @llvm.dbg.declare(metadata ptr %expected, metadata !106, metadata !DIExpression()), !dbg !107
  store i32 1, ptr %expected, align 4, !dbg !107
  store i32 2, ptr %.atomictmp, align 4, !dbg !108
  %0 = load i32, ptr %expected, align 4, !dbg !108
  %1 = load i32, ptr %.atomictmp, align 4, !dbg !108
  %2 = cmpxchg ptr @y, i32 %0, i32 %1 monotonic monotonic, align 4, !dbg !108
  %3 = extractvalue { i32, i1 } %2, 0, !dbg !108
  %4 = extractvalue { i32, i1 } %2, 1, !dbg !108
  br i1 %4, label %cmpxchg.continue, label %cmpxchg.store_expected, !dbg !108

cmpxchg.store_expected:                           ; preds = %entry
  store i32 %3, ptr %expected, align 4, !dbg !108
  br label %cmpxchg.continue, !dbg !108

cmpxchg.continue:                                 ; preds = %cmpxchg.store_expected, %entry
  %frombool = zext i1 %4 to i8, !dbg !108
  store i8 %frombool, ptr %cmpxchg.bool, align 1, !dbg !108
  %5 = load i8, ptr %cmpxchg.bool, align 1, !dbg !108
  %tobool = trunc i8 %5 to i1, !dbg !108
  ret ptr null, !dbg !109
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
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 180, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 120, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 15)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 180, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 180, type: !30, isLocal: true, isDefinition: true)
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
!64 = !DILocation(line: 166, column: 21, scope: !50)
!65 = !DILocation(line: 166, column: 5, scope: !50)
!66 = !DILocation(line: 170, column: 18, scope: !50)
!67 = !DILocation(line: 170, column: 5, scope: !50)
!68 = !DILocation(line: 171, column: 18, scope: !50)
!69 = !DILocation(line: 171, column: 5, scope: !50)
!70 = !DILocation(line: 173, column: 18, scope: !50)
!71 = !DILocation(line: 173, column: 5, scope: !50)
!72 = !DILocation(line: 180, column: 5, scope: !50)
!73 = !DILocation(line: 189, column: 5, scope: !50)
!74 = distinct !DISubprogram(name: "publish", scope: !18, file: !18, line: 19, type: !75, scopeLine: 19, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !53)
!75 = !DISubroutineType(types: !76)
!76 = !{!77, !77}
!77 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: null, size: 64)
!78 = !DILocalVariable(name: "unused", arg: 1, scope: !74, file: !18, line: 19, type: !77)
!79 = !DILocation(line: 19, column: 28, scope: !74)
!80 = !DILocation(line: 23, column: 5, scope: !74)
!81 = !DILocation(line: 31, column: 5, scope: !74)
!82 = !DILocation(line: 33, column: 5, scope: !74)
!83 = distinct !DISubprogram(name: "observe", scope: !18, file: !18, line: 36, type: !75, scopeLine: 36, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !53)
!84 = !DILocalVariable(name: "unused", arg: 1, scope: !83, file: !18, line: 36, type: !77)
!85 = !DILocation(line: 36, column: 28, scope: !83)
!86 = !DILocalVariable(name: "flag", scope: !83, file: !18, line: 37, type: !36)
!87 = !DILocation(line: 37, column: 9, scope: !83)
!88 = !DILocation(line: 53, column: 12, scope: !83)
!89 = !DILocation(line: 53, column: 10, scope: !83)
!90 = !DILocalVariable(name: "active", scope: !83, file: !18, line: 56, type: !91)
!91 = !DIBasicType(name: "_Bool", size: 8, encoding: DW_ATE_boolean)
!92 = !DILocation(line: 56, column: 10, scope: !83)
!93 = !DILocation(line: 56, column: 19, scope: !83)
!94 = !DILocation(line: 56, column: 24, scope: !83)
!95 = !DILocation(line: 60, column: 9, scope: !96)
!96 = distinct !DILexicalBlock(scope: !83, file: !18, line: 60, column: 9)
!97 = !DILocation(line: 60, column: 9, scope: !83)
!98 = !DILocation(line: 64, column: 21, scope: !99)
!99 = distinct !DILexicalBlock(scope: !96, file: !18, line: 60, column: 17)
!100 = !DILocation(line: 64, column: 19, scope: !99)
!101 = !DILocation(line: 66, column: 5, scope: !99)
!102 = !DILocation(line: 67, column: 5, scope: !83)
!103 = distinct !DISubprogram(name: "extend", scope: !18, file: !18, line: 71, type: !75, scopeLine: 71, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !53)
!104 = !DILocalVariable(name: "unused", arg: 1, scope: !103, file: !18, line: 71, type: !77)
!105 = !DILocation(line: 71, column: 27, scope: !103)
!106 = !DILocalVariable(name: "expected", scope: !103, file: !18, line: 72, type: !36)
!107 = !DILocation(line: 72, column: 9, scope: !103)
!108 = !DILocation(line: 73, column: 5, scope: !103)
!109 = !DILocation(line: 75, column: 5, scope: !103)
