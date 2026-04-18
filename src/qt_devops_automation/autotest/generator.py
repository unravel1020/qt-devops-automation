"""
测试代码生成器 - 智能分析C++代码并生成Qt Test和Google Test测试
"""

import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass, field
from jinja2 import Template
import clang.cindex


@dataclass
class FunctionInfo:
    "函数信息"
    name: str
    class_name: Optional[str]
    return_type: str
    parameters: List[Dict[str, str]]
    is_public: bool = True
    is_static: bool = False
    is_virtual: bool = False
    docstring: str = ""
    file_path: Path = field(default_factory=Path)
    line_number: int = 0
    
    @property
    def full_name(self) -> str:
        if self.class_name:
            return f"{self.class_name}::{self.name}"
        return self.name


@dataclass
class ClassInfo:
    "类信息"
    name: str
    methods: List[FunctionInfo] = field(default_factory=list)
    base_classes: List[str] = field(default_factory=list)
    is_qobject: bool = False
    file_path: Path = field(default_factory=Path)
    line_number: int = 0


@dataclass
class TestCase:
    "测试用例"
    name: str
    description: str
    function_under_test: str
    test_data: List[Dict[str, Any]] = field(default_factory=list)
    setup_code: str = ""
    teardown_code: str = ""
    assertions: List[str] = field(default_factory=list)


class TestTemplate:
    "测试模板"
    
    QTEST_TEMPLATE = '''#include <QtTest>
#include "{{ header_file }}"

class Test{{ class_name }} : public QObject
{
    Q_OBJECT

private slots:
{% for test in test_cases %}
    void {{ test.name }}();
{% endfor %}
{% if has_test_data %}
{% for test in data_driven_tests %}
    void {{ test.name }}_data();
{% endfor %}
{% endif %}

private:
    {{ class_name }} *m_obj = nullptr;
};

void Test{{ class_name }}::initTestCase()
{
    // 初始化测试环境
}

void Test{{ class_name }}::cleanupTestCase()
{
    // 清理测试环境
}

void Test{{ class_name }}::init()
{
    m_obj = new {{ class_name }}();
}

void Test{{ class_name }}::cleanup()
{
    delete m_obj;
    m_obj = nullptr;
}

{% for test in test_cases %}
void Test{{ class_name }}::{{ test.name }}()
{
    {{ test.setup_code }}
    
    // 测试实施
    {% for assertion in test.assertions %}
    {{ assertion }}
    {% endfor %}
    
    {{ test.teardown_code }}
}

{% endfor %}
{% if has_test_data %}
{% for test in data_driven_tests %}
void Test{{ class_name }}::{{ test.name }}_data()
{
    QTest::addColumn<{{ test.input_type }}>("input");
    QTest::addColumn<{{ test.expected_type }}>("expected");
    
    {% for data in test.test_data %}
    QTest::newRow("{{ data.name }}") << {{ data.input }} << {{ data.expected }};
    {% endfor %}
}

{% endfor %}
{% endif %}
QTEST_MAIN(Test{{ class_name }})
#include "test_{{ class_name|lower }}.moc"
'''

    GTEST_TEMPLATE = '''#include <gtest/gtest.h>
#include "{{ header_file }}"

class {{ class_name }}Test : public ::testing::Test {
protected:
    void SetUp() override {
        // 每个测试前执行
        m_obj = std::make_unique<{{ class_name }}>();
    }

    void TearDown() override {
        // 每个测试后执行
        m_obj.reset();
    }

    std::unique_ptr<{{ class_name }}> m_obj;
};

{% for test in test_cases %}
TEST_F({{ class_name }}Test, {{ test.name }}) {
    {{ test.setup_code }}
    
    // 测试实施
    {% for assertion in test.assertions %}
    {{ assertion }}
    {% endfor %}
    
    {{ test.teardown_code }}
}

{% endfor %}
{% if has_param_tests %}
{% for test in param_tests %}
TEST_P({{ class_name }}Test, {{ test.name }}) {
    auto param = GetParam();
    {{ test.code }}
}

{% endfor %}
INSTANTIATE_TEST_SUITE_P(
    {{ class_name }}Values,
    {{ class_name }}Test,
    ::testing::Values(
        {% for value in param_values %}
        {{ value }}{% if not loop.last %},{% endif %}
        {% endfor %}
    )
);
{% endif %}
'''


class TestGenerator:
    "测试代码生成器"
    
    def __init__(self, framework: str = "qttest"):
        """
        初始化测试生成器
        
        Args:
            framework: 测试框架 (qttest, gtest, catch2)
        """
        self.framework = framework
        self.index = clang.cindex.Index.create()
        
    def analyze_header(self, header_path: Path) -> List[ClassInfo]:
        """
        分析头文件提取类和函数信息
        
        Args:
            header_path: 头文件路径
            
        Returns:
            类信息列表
        """
        classes = []
        
        try:
            # 解析文件
            tu = self.index.parse(
                str(header_path),
                ['-x', 'c++', '-std=c++17', '-I/usr/include', '-I/usr/local/include']
            )
            
            for cursor in tu.cursor.walk_preorder():
                if cursor.kind == clang.cindex.CursorKind.CLASS_DECL:
                    class_info = self._parse_class(cursor, header_path)
                    if class_info:
                        classes.append(class_info)
                        
        except Exception as e:
            # 如果clang解析失败，使用正则表达式备选方案
            classes = self._fallback_parse(header_path)
            
        return classes
    
    def _parse_class(self, cursor, header_path: Path) -> Optional[ClassInfo]:
        "解析类定义"
        class_name = cursor.spelling
        if not class_name:
            return None
        
        class_info = ClassInfo(
            name=class_name,
            file_path=header_path,
            line_number=cursor.location.line
        )
        
        # 检查是否是QObject子类
        for child in cursor.get_children():
            if child.kind == clang.cindex.CursorKind.BASE_SPECIFIER:
                base_name = child.type.spelling
                class_info.base_classes.append(base_name)
                if "QObject" in base_name:
                    class_info.is_qobject = True
        
        # 解析方法
        for child in cursor.get_children():
            if child.kind in (clang.cindex.CursorKind.CXX_METHOD, 
                             clang.cindex.CursorKind.FUNCTION_TEMPLATE):
                method = self._parse_method(child, class_name)
                if method:
                    class_info.methods.append(method)
        
        return class_info
    
    def _parse_method(self, cursor, class_name: str) -> Optional[FunctionInfo]:
        "解析方法"
        method_name = cursor.spelling
        if not method_name or method_name.startswith("~"):
            return None
        
        # 检查访问级别
        is_public = cursor.access_specifier == clang.cindex.AccessSpecifier.PUBLIC
        
        # 解析返回类型
        return_type = cursor.result_type.spelling
        
        # 解析参数
        params = []
        for arg in cursor.get_arguments():
            params.append({
                "name": arg.spelling,
                "type": arg.type.spelling
            })
        
        # 检查是否静态/虚函数
        is_static = cursor.is_static_method()
        is_virtual = cursor.is_virtual_method()
        
        return FunctionInfo(
            name=method_name,
            class_name=class_name,
            return_type=return_type,
            parameters=params,
            is_public=is_public,
            is_static=is_static,
            is_virtual=is_virtual,
            line_number=cursor.location.line
        )
    
    def _fallback_parse(self, header_path: Path) -> List[ClassInfo]:
        "备选解析方案 - 使用正则表达式"
        content = header_path.read_text(encoding="utf-8", errors="ignore")
        classes = []
        
        # 匹配类定义
        class_pattern = re.compile(
            r'class\s+(?:Q_\w+\s+)?(\w+)\s*(?::\s*(?:public|protected|private)\s+(\w+))?\s*\{',
            re.MULTILINE
        )
        
        # 匹配方法定义
        method_pattern = re.compile(
            r'(?:virtual\s+)?(?:static\s+)?(?:const\s+)?(?:explicit\s+)?'
            r'([\w:<>,\s*]+?)\s+(\w+)\s*\((.*?)\)\s*(?:const)?\s*(?:override)?\s*(?:=\s*0)?\s*;',
            re.MULTILINE
        )
        
        for match in class_pattern.finditer(content):
            class_name = match.group(1)
            base_class = match.group(2)
            
            class_info = ClassInfo(
                name=class_name,
                is_qobject=base_class == "QObject" if base_class else False
            )
            
            if base_class:
                class_info.base_classes.append(base_class)
            
            # 在类定义后面查找方法
            class_end = content.find("};", match.end())
            class_body = content[match.end():class_end]
            
            for method_match in method_pattern.finditer(class_body):
                return_type = method_match.group(1).strip()
                method_name = method_match.group(2)
                params_str = method_match.group(3)
                
                # 解析参数
                params = []
                if params_str.strip():
                    for param in params_str.split(","):
                        param = param.strip()
                        if param:
                            parts = param.rsplit(" ", 1)
                            if len(parts) == 2:
                                params.append({
                                    "type": parts[0],
                                    "name": parts[1].replace("&", "").replace("*", "")
                                })
                
                # 检查是否是QObject特有方法
                if method_name in ["metaObject", "qt_metacast", "qt_metacall"]:
                    continue
                
                method = FunctionInfo(
                    name=method_name,
                    class_name=class_name,
                    return_type=return_type,
                    parameters=params,
                    is_public=True  # 默认为public
                )
                class_info.methods.append(method)
            
            classes.append(class_info)
        
        return classes
    
    def generate_tests_for_class(
        self, 
        class_info: ClassInfo, 
        output_dir: Path
    ) -> Path:
        """
        为类生成测试代码
        
        Args:
            class_info: 类信息
            output_dir: 输出目录
            
        Returns:
            生成的测试文件路径
        """
        # 生成测试用例
        test_cases = self._generate_test_cases(class_info)
        
        # 选择模板
        if self.framework == "qttest":
            template_str = TestTemplate.QTEST_TEMPLATE
        elif self.framework == "gtest":
            template_str = TestTemplate.GTEST_TEMPLATE
        else:
            raise ValueError(f"不支持的测试框架: {self.framework}")
        
        template = Template(template_str)
        
        # 准备模板数据
        template_data = {
            "class_name": class_info.name,
            "header_file": f"{class_info.name.lower()}.h",
            "test_cases": [self._test_case_to_dict(tc) for tc in test_cases],
            "has_test_data": any(tc.test_data for tc in test_cases),
            "has_param_tests": False,
        }
        
        # 渲染模板
        test_code = template.render(**template_data)
        
        # 保存测试文件
        test_filename = f"test_{class_info.name.lower()}.cpp"
        output_path = output_dir / test_filename
        output_path.write_text(test_code, encoding="utf-8")
        
        return output_path
    
    def _generate_test_cases(self, class_info: ClassInfo) -> List[TestCase]:
        "为类生成测试用例"
        test_cases = []
        
        # 筛选需要测试的方法（public方法）
        testable_methods = [
            m for m in class_info.methods 
            if m.is_public and not m.name.startswith("_")
        ]
        
        for method in testable_methods:
            test_case = self._create_test_for_method(method, class_info)
            if test_case:
                test_cases.append(test_case)
        
        # 添加构造函数测试
        constructor_test = self._create_constructor_test(class_info)
        if constructor_test:
            test_cases.insert(0, constructor_test)
        
        return test_cases
    
    def _create_test_for_method(
        self, 
        method: FunctionInfo, 
        class_info: ClassInfo
    ) -> Optional[TestCase]:
        "为单个方法创建测试用例"
        test_name = f"test{method.name}"
        
        assertions = []
        setup_code = ""
        
        # 根据返回类型生成断言
        if method.return_type == "void":
            # void方法 - 调用后检查状态
            call = f"m_obj->{method.name}("
            call += ", ".join([p["name"] for p in method.parameters])
            call += ");"
            setup_code += call + "\n    "
            
            # 添加状态验证
            assertions.append("// TODO: 验证状态变化")
            
        elif method.return_type in ["bool", "int"]:
            # 返回基本类型
            call = f"auto result = m_obj->{method.name}("
            call += ", ".join([self._get_test_value(p["type"]) for p in method.parameters])
            call += ");"
            setup_code += call + "\n    "
            
            if method.return_type == "bool":
                assertions.append("QVERIFY(result);  // 或 QCOMPARE(result, true)")
            else:
                assertions.append("QCOMPARE(result, 0);  // 更新为期望值")
                
        elif "QString" in method.return_type:
            call = f"auto result = m_obj->{method.name}("
            call += ", ".join([self._get_test_value(p["type"]) for p in method.parameters])
            call += ");"
            setup_code += call + "\n    "
            assertions.append('QCOMPARE(result, QString("expected_value"));')
            
        else:
            # 其他类型
            call = f"auto result = m_obj->{method.name}("
            call += ", ".join([self._get_test_value(p["type"]) for p in method.parameters])
            call += ");"
            setup_code += call + "\n    "
            assertions.append("// TODO: 验证返回值")
        
        return TestCase(
            name=test_name,
            description=f"测试 {method.full_name}",
            function_under_test=method.full_name,
            setup_code=setup_code,
            assertions=assertions
        )
    
    def _create_constructor_test(self, class_info: ClassInfo) -> Optional[TestCase]:
        "创建构造函数测试"
        assertions = [
            f"QVERIFY(m_obj != nullptr);",
            f"QCOMPARE(m_obj->metaObject()->className(), \"{class_info.name}\");"
        ] if class_info.is_qobject else [
            f"QVERIFY(m_obj != nullptr);"
        ]
        
        return TestCase(
            name="testConstructor",
            description=f"测试 {class_info.name} 构造函数",
            function_under_test=f"{class_info.name}::{class_info.name}",
            assertions=assertions
        )
    
    def _get_test_value(self, param_type: str) -> str:
        "根据参数类型生成测试值"
        type_lower = param_type.lower()
        
        if "int" in type_lower:
            return "42"
        elif "double" in type_lower or "float" in type_lower:
            return "3.14"
        elif "bool" in type_lower:
            return "true"
        elif "string" in type_lower or "qstring" in type_lower:
            return 'QString("test")'
        elif "char" in type_lower and "*" in type_lower:
            return '"test"'
        else:
            return f"{param_type}()"  # 默认构造
    
    def _test_case_to_dict(self, test_case: TestCase) -> Dict[str, Any]:
        "将测试用例转换为字典"
        return {
            "name": test_case.name,
            "description": test_case.description,
            "setup_code": test_case.setup_code,
            "teardown_code": test_case.teardown_code,
            "assertions": test_case.assertions,
            "test_data": test_case.test_data,
        }
    
    def generate_cmake_test_target(
        self, 
        test_files: List[Path], 
        output_path: Path,
        project_name: str = "MyQtProject"
    ) -> Path:
        """
        生成CMake测试配置
        
        Args:
            test_files: 测试文件列表
            output_path: 输出路径
            project_name: 项目名称
            
        Returns:
            CMakeLists.txt路径
        """
        cmake_content = f'''# 自动生成的测试CMake配置
# 项目: {project_name}

enable_testing()

# 查找测试框架
'''
        
        if self.framework == "qttest":
            cmake_content += '''
find_package(Qt6 REQUIRED COMPONENTS Test)
set(TEST_LIBS Qt6::Test)
'''
        elif self.framework == "gtest":
            cmake_content += '''
find_package(GTest REQUIRED)
set(TEST_LIBS GTest::gtest GTest::gtest_main)
'''
        
        cmake_content += f'''

# 测试可执行文件
set(TEST_SOURCES
'''
        
        for test_file in test_files:
            cmake_content += f'    ${{CMAKE_CURRENT_SOURCE_DIR}}/{test_file.name}\n'
        
        cmake_content += f''')

# 创建测试可执行文件
add_executable({project_name}_tests ${{TEST_SOURCES}})

target_link_libraries({project_name}_tests
    PRIVATE
    ${{TEST_LIBS}}
    # 添加项目库依赖
    ${{PROJECT_NAME}}::core
)

# 添加测试
add_test(NAME {project_name}_tests COMMAND {project_name}_tests)

# 设置测试属性
set_tests_properties({project_name}_tests PROPERTIES
    TIMEOUT 300
    ENVIRONMENT "QT_QPA_PLATFORM=offscreen"
)
'''
        
        output_path.write_text(cmake_content, encoding="utf-8")
        return output_path
