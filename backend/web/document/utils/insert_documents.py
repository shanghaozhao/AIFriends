import lancedb
from langchain_community.document_loaders import TextLoader
from langchain_community.vectorstores import LanceDB
from langchain_text_splitters import RecursiveCharacterTextSplitter

from web.document.utils.custom_embeddings import CustomEmbeddings

# 将文档切分成向量并插入创建向量数据库
def insert_documents():
    loader = TextLoader("./web/document/data.txt",encoding='utf-8')
    documents = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)
    texts = text_splitter.split_documents(documents)
    print(f"已经分割{len(texts)} 行数据")

    embeddings = CustomEmbeddings()
    db_connection = lancedb.connect("./web/document/lancedb_storage")
    vector_db = LanceDB.from_documents(
        documents = texts,
        embedding = embeddings,
        connection = db_connection,
        table_name = "my_knowledge_base",
        mode = "overwrite",
    )
    print(f"已经插入{vector_db._table.count_rows()} 行数据")
