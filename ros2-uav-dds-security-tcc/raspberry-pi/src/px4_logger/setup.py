from setuptools import setup
package_name = 'px4_logger'
setup(
    name=package_name,
    version='0.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Luiza Oliveira',
    maintainer_email='luiza.obc@gmail.com',
    description='PX4 flight logger',
    license='All rights reserved',
    tests_require=['pytest'],
    entry_points={'console_scripts': ['logger_node = px4_logger.logger_node:main']},
)
