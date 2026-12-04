; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@x = internal global i32 0, align 4, !dbg !0
@.str = private unnamed_addr constant [52 x i8] c"atomic_load_explicit(&x, memory_order_relaxed) == 3\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !45 {
entry:
  %retval = alloca i32, align 4
  %limit = alloca i32, align 4
  %i = alloca i32, align 4
  %.atomictmp = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %atomic-temp1 = alloca i32, align 4
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %limit, metadata !49, metadata !DIExpression()), !dbg !51
  store volatile i32 3, ptr %limit, align 4, !dbg !51
  call void @llvm.dbg.declare(metadata ptr %i, metadata !52, metadata !DIExpression()), !dbg !54
  store i32 0, ptr %i, align 4, !dbg !54
  br label %for.cond, !dbg !55

for.cond:                                         ; preds = %for.inc, %entry
  %0 = load i32, ptr %i, align 4, !dbg !56
  %1 = load volatile i32, ptr %limit, align 4, !dbg !58
  %cmp = icmp slt i32 %0, %1, !dbg !59
  br i1 %cmp, label %for.body, label %for.end, !dbg !60

for.body:                                         ; preds = %for.cond
  store i32 1, ptr %.atomictmp, align 4, !dbg !61
  %2 = load i32, ptr %.atomictmp, align 4, !dbg !61
  %3 = atomicrmw add ptr @x, i32 %2 monotonic, align 4, !dbg !61
  store i32 %3, ptr %atomic-temp, align 4, !dbg !61
  %4 = load i32, ptr %atomic-temp, align 4, !dbg !61
  br label %for.inc, !dbg !63

for.inc:                                          ; preds = %for.body
  %5 = load i32, ptr %i, align 4, !dbg !64
  %inc = add nsw i32 %5, 1, !dbg !64
  store i32 %inc, ptr %i, align 4, !dbg !64
  br label %for.cond, !dbg !65, !llvm.loop !66

for.end:                                          ; preds = %for.cond
  %6 = load atomic i32, ptr @x monotonic, align 4, !dbg !69
  store i32 %6, ptr %atomic-temp1, align 4, !dbg !69
  %7 = load i32, ptr %atomic-temp1, align 4, !dbg !69
  %cmp2 = icmp eq i32 %7, 3, !dbg !69
  br i1 %cmp2, label %cond.true, label %cond.false, !dbg !69

cond.true:                                        ; preds = %for.end
  br label %cond.end, !dbg !69

cond.false:                                       ; preds = %for.end
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 142, ptr noundef @__PRETTY_FUNCTION__.main) #3, !dbg !69
  unreachable, !dbg !69

8:                                                ; No predecessors!
  br label %cond.end, !dbg !69

cond.end:                                         ; preds = %8, %cond.true
  ret i32 0, !dbg !70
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
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 142, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 416, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 52)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 142, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 142, type: !30, isLocal: true, isDefinition: true)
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
!49 = !DILocalVariable(name: "limit", scope: !45, file: !18, line: 138, type: !50)
!50 = !DIDerivedType(tag: DW_TAG_volatile_type, baseType: !36)
!51 = !DILocation(line: 138, column: 18, scope: !45)
!52 = !DILocalVariable(name: "i", scope: !53, file: !18, line: 139, type: !36)
!53 = distinct !DILexicalBlock(scope: !45, file: !18, line: 139, column: 5)
!54 = !DILocation(line: 139, column: 14, scope: !53)
!55 = !DILocation(line: 139, column: 10, scope: !53)
!56 = !DILocation(line: 139, column: 21, scope: !57)
!57 = distinct !DILexicalBlock(scope: !53, file: !18, line: 139, column: 5)
!58 = !DILocation(line: 139, column: 25, scope: !57)
!59 = !DILocation(line: 139, column: 23, scope: !57)
!60 = !DILocation(line: 139, column: 5, scope: !53)
!61 = !DILocation(line: 140, column: 9, scope: !62)
!62 = distinct !DILexicalBlock(scope: !57, file: !18, line: 139, column: 37)
!63 = !DILocation(line: 141, column: 5, scope: !62)
!64 = !DILocation(line: 139, column: 32, scope: !57)
!65 = !DILocation(line: 139, column: 5, scope: !57)
!66 = distinct !{!66, !60, !67, !68}
!67 = !DILocation(line: 141, column: 5, scope: !53)
!68 = !{!"llvm.loop.mustprogress"}
!69 = !DILocation(line: 142, column: 5, scope: !45)
!70 = !DILocation(line: 189, column: 5, scope: !45)
