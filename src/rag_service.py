import os
from langchain_community.document_loaders import DirectoryLoader, TextLoader,PyPDFLoader,CSVLoader
from langchain_community.embeddings import DashScopeEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_chroma import Chroma


class RagEngine:
    def __init__(self, data_dir: str = "data", persist_dir: str = "./chroma_db"):
        """
        初始化 RAG 引擎
        :param data_dir: Markdown 文档存放目录
        :param persist_dir: Chroma 向量数据库本地持久化目录
        """
        self.data_dir = data_dir
        self.persist_dir = persist_dir

        self.embeddings = DashScopeEmbeddings(model="text-embedding-v3")

        # 初始化文本切分器
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=400,
            chunk_overlap=50
        )

        self.vector_store = None
        self.retriever = None

        # 启动时自动构建或加载知识库
        self._init_knowledge_base()

    def _init_knowledge_base(self):
        print("📚 [RagEngine] 正在启动并构建/加载知识大脑...")

        docs = []

        # --- 核心改动 2：遍历 data 目录，根据后缀名自动选择解析器 ---
        if os.path.exists(self.data_dir):
            for root, _, files in os.walk(self.data_dir):
                for file in files:
                    file_path = os.path.join(root, file)
                    ext = os.path.splitext(file)[1].lower()

                    try:
                        if ext in ['.md', '.txt']:
                            loader = TextLoader(file_path, encoding='utf-8')
                            docs.extend(loader.load())
                        elif ext == '.pdf':
                            loader = PyPDFLoader(file_path)
                            docs.extend(loader.load())
                        elif ext == '.csv':
                            loader = CSVLoader(file_path, encoding='utf-8')
                            docs.extend(loader.load())
                        else:
                            print(f"⚠️ [RagEngine] 暂不支持的文件格式，已跳过: {file}")
                    except Exception as e:
                        print(f"❌ [RagEngine] 加载文件 {file} 失败: {e}")
        else:
            print(f"⚠️ [RagEngine] 数据目录 {self.data_dir} 不存在。")

        if not docs:
            print("⚠️ [RagEngine] 未找到有效文档，跳过向量化构建。")
            return

        print(f"✅ [RagEngine] 成功解析并加载了 {len(docs)} 个文档片段源。")

        # 2. 切分文档
        splits = self.text_splitter.split_documents(docs)

        # 3. 初始化/更新 Chroma 向量数据库
        self.vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embeddings,
            persist_directory=self.persist_dir
        )

        # 4. 构建检索器 (提取 Top-3 最相关的切片)
        self.retriever = self.vector_store.as_retriever(search_kwargs={"k": 3})
        print("✅ [RagEngine] Chroma 向量检索器就绪！可以开始专业答疑了。")

    def retrieve(self, question: str) -> str:
        """
        对外暴露的检索接口
        :param question: 用户的提问
        :return: 拼接好的上下文文本片段
        """
        if not self.retriever:
            return "对不起，知识库尚未初始化完成。"

        print(f"🔍 [RagEngine] 正在检索: '{question}'")
        retrieved_docs = self.retriever.invoke(question)

        # 将匹配到的文档块拼接成字符串返回
        context = "\n\n".join([doc.page_content for doc in retrieved_docs])
        return context