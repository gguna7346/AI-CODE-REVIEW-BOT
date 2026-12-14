from app.ai_service import review_code


test_patch = """
@@ -10,6 +10,10 @@
 def divide(a, b):

-    return a / b

+    if b == 0:
+        raise ValueError("Cannot divide by zero")
+    return a / b
"""


review = review_code(test_patch)

print("========== AI CODE REVIEW ==========")
print(review)